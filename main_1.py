import asyncio
import re
import os
import json
import random
from datetime import datetime, timedelta
from pyrogram import Client, filters, idle
from pyrogram.errors import FloodWait, SessionPasswordNeeded, PhoneCodeInvalid, PhoneCodeExpired, UserNotParticipant, PeerIdInvalid
from pyrogram.enums import ChatType
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message

# --- الإعدادات الأساسية من متغيرات البيئة ---
API_ID = int(os.environ.get("API_ID", 33957094))
API_HASH = os.environ.get("API_HASH", "35e04f65846f09700aac0696a59f1a37")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8503926746:AAGKYcSgzTO59NDa_D0khr4Y2mJMy0XHX7c")
ADMIN_IDS = [int(id) for id in os.environ.get("ADMIN_IDS", "7853478744").split(",")]
DATA_FILE = "bot_config.json"

# --- قائمة بجميع بدائل البروكسي (سيجربها البوت حتى يعمل واحد) ---
PROXY_OPTIONS = []

# --- متغيرات الحالة العالمية ---
is_posting = False
is_monitoring = True
USERBOT_CLIENTS = {}
USERBOT_SESSIONS_STRINGS = {}
SETTINGS = {
    'post_interval': 3,
    'encryption': True,
    'is_monitoring': True,
    'is_posting': False,
    'target_words': ["ابي", "احد", "يسوي", "تسوي", "يحل", "ابغى", "تحل", "بغيت", "يعرف", "تعرف", "تعرفون"],
    'reply_message': """👋 **مرحباً!**\nنحن هنا لمساعدتك! يمكنك التواصل معنا للحصول على المساعدة في:\n✅ حل المشكلات والطلبات البرمجية\n✅ الإجابة على استفساراتك\n✅ تقديم النصائح والإرشادات\n\n📱 **للتواصل:** @username\nنحن في انتظارك! ✨"""
}
MESSAGES = {}
TEMP_DATA = {}
REPLIED_USERS = {}
SELECTED_PROXY = None
app = None # سيتم تهيئة البوت هنا لاحقاً

# --- دالة لتجربة البروكسيات والعمل بأول واحد ناجح ---
async def create_client_with_proxy():
    print("🔍 جاري البحث عن بروكسي يعمل...")
    
    # إذا كان هناك بروكسي محدد في متغيرات البيئة، استخدمه أولاً
    env_proxy = os.environ.get("PROXY")
    if env_proxy:
        try:
            proxy_parts = env_proxy.split("://")
            if len(proxy_parts) == 2:
                scheme = proxy_parts[0]
                host_port = proxy_parts[1].split(":")
                if len(host_port) == 2:
                    proxy = {
                        "scheme": scheme,
                        "hostname": host_port[0],
                        "port": int(host_port[1])
                    }
                    print(f"📡 محاولة البروكسي من البيئة: {scheme}://{host_port[0]}:{host_port[1]}")
                    test_client = Client(
                        "test_connection",
                        api_id=API_ID,
                        api_hash=API_HASH,
                        proxy=proxy,
                        in_memory=True
                    )
                    await test_client.connect()
                    await test_client.get_me()
                    await test_client.disconnect()
                    print(f"✅ نجح الاتصال بالبروكسي من البيئة!")
                    return proxy
        except Exception as e:
            print(f"❌ فشل البروكسي من البيئة: {e}")
    
    # جرب البروكسيات المحددة مسبقاً
    for i, proxy in enumerate(PROXY_OPTIONS, 1):
        try:
            print(f"📡 محاولة {i}: {proxy['scheme']}://{proxy['hostname']}:{proxy['port']}")
            test_client = Client(
                "test_connection",
                api_id=API_ID,
                api_hash=API_HASH,
                proxy=proxy,
                in_memory=True
            )
            await test_client.connect()
            await test_client.get_me()
            await test_client.disconnect()
            print(f"✅ نجح الاتصال بالبروكسي {i}!")
            return proxy
        except Exception as e:
            print(f"❌ فشل البروكسي {i}: {e}")
            continue
    
    print("⚠️ لم يعمل أي بروكسي، سأحاول بدون بروكسي")
    return None

# --- إدارة البيانات ---
def load_data():
    global MESSAGES, SETTINGS, USERBOT_SESSIONS_STRINGS, is_monitoring, is_posting, REPLIED_USERS
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                MESSAGES.update(data.get('messages', {}))
                SETTINGS.update(data.get('settings', SETTINGS))
                USERBOT_SESSIONS_STRINGS.update(data.get('userbot_sessions', {}))
                REPLIED_USERS.update(data.get('replied_users', {}))
                is_monitoring = SETTINGS.get('is_monitoring', True)
                is_posting = SETTINGS.get('is_posting', False)
        except json.JSONDecodeError:
            print("❌ خطأ في قراءة ملف البيانات JSON. سيتم إنشاء ملف جديد.")
        except Exception as e:
            print(f"❌ خطأ غير متوقع عند تحميل البيانات: {e}")

def save_data():
    global is_monitoring, is_posting
    SETTINGS['is_monitoring'] = is_monitoring
    SETTINGS['is_posting'] = is_posting
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump({
            'messages': MESSAGES,
            'settings': SETTINGS,
            'userbot_sessions': USERBOT_SESSIONS_STRINGS,
            'replied_users': REPLIED_USERS
        }, f, indent=4, ensure_ascii=False)

async def initialize_userbots():
    global USERBOT_CLIENTS
    for phone, session_string in USERBOT_SESSIONS_STRINGS.items():
        try:
            user_client = Client(
                name=f"userbot_{phone.replace('+', '')}",
                api_id=API_ID,
                api_hash=API_HASH,
                session_string=session_string,
                proxy=SELECTED_PROXY
            )
            await user_client.connect()
            me = await user_client.get_me()
            USERBOT_CLIENTS[phone] = user_client
            print(f"✅ تم إعادة تفعيل حساب اليوزر: {me.first_name} ({phone})")
        except Exception as e:
            print(f"❌ فشل إعادة تفعيل حساب اليوزر {phone}: {e}")
            # إزالة الجلسة الفاشلة
            USERBOT_SESSIONS_STRINGS.pop(phone, None)
            save_data()

# --- وظائف المساعدة ---
def contains_target_word(text):
    if not text:
        return False, None
    text = text.lower()
    for word in SETTINGS['target_words']:
        if word in text:
            return True, word
    return False, None

def encrypt_text(text):
    if not SETTINGS.get('encryption') or not text:
        return text
    zero_width_chars = ['\u200B', '\u200C', '\u200D', '\uFEFF']
    words = text.split()
    result = []
    for word in words:
        if len(word) > 1:
            pos = random.randint(1, len(word) - 1)
            new_word = word[:pos] + random.choice(zero_width_chars) + word[pos:]
        else:
            new_word = word + random.choice(zero_width_chars)
        result.append(new_word)
    return " ".join(result)

# --- واجهة الأزرار ---
def main_menu():
    enc_status = "✅ مفعل" if SETTINGS.get('encryption') else "❌ معطل"
    mon_status = "✅ مفعل" if is_monitoring else "❌ معطل"
    post_status = "🚀 جاري النشر" if is_posting else "🛑 متوقف"
    proxy_status = "✅ مفعل" if SELECTED_PROXY else "❌ معطل (اتصال مباشر)"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة حساب", callback_data="add_account"),
         InlineKeyboardButton("🗑 حذف حساب", callback_data="del_account")],
        [InlineKeyboardButton("📝 ضبط الرسالة", callback_data="set_msg"),
         InlineKeyboardButton("⏱ ضبط الوقت", callback_data="set_time")],
        [InlineKeyboardButton(f"النشر: {post_status}", callback_data="toggle_post")],
        [InlineKeyboardButton(f"🛡 التشفير: {enc_status}", callback_data="toggle_enc"),
         InlineKeyboardButton(f"🌐 البروكسي: {proxy_status}", callback_data="proxy_status")],
        [InlineKeyboardButton(f"🎯 المراقبة: {mon_status}", callback_data="toggle_monitor"),
         InlineKeyboardButton("📊 الحالة", callback_data="status")],
        [InlineKeyboardButton("📢 المجموعات المشتركة", callback_data="view_chats")],
        [InlineKeyboardButton("➕ كلمات المراقبة", callback_data="add_target_word"),
         InlineKeyboardButton("➖ كلمات المراقبة", callback_data="del_target_word")],
        [InlineKeyboardButton("💬 رسالة الرد التلقائي", callback_data="set_reply_msg")],
        [InlineKeyboardButton("🔄 مسح قائمة الردود", callback_data="clear_replied_users")]
    ])

# --- معالج المراقبة التلقائية ---
async def monitor_handler(client, message):
    if not is_monitoring or not message.from_user or message.from_user.is_bot:
        return
    
    found, word = contains_target_word(message.text)
    if found:
        user_id = message.from_user.id
        # التحقق من عدم الرد على نفس المستخدم خلال 24 ساعة
        if user_id in REPLIED_USERS and datetime.now() < datetime.fromisoformat(REPLIED_USERS[user_id]) + timedelta(hours=24):
            return
        
        try:
            # محاولة إرسال الرسالة في الخاص
            await client.send_message(user_id, SETTINGS['reply_message'])
            REPLIED_USERS[user_id] = datetime.now().isoformat()
            save_data()
            print(f"✅ رد على {message.from_user.first_name} ({user_id}) - كلمة: {word}")
        except PeerIdInvalid:
            print(f"⚠️ لا يمكن الرد على {message.from_user.first_name} ({user_id}) في الخاص (لم يبدأ البوت).")
        except Exception as e:
            print(f"❌ خطأ في الرد على {message.from_user.first_name} ({user_id}): {e}")

# --- معالج أوامر البوت ---
async def start_cmd(client, message):
    if message.from_user.id not in ADMIN_IDS:
        await message.reply_text("❌ أنت غير مصرح لك باستخدام هذا البوت.")
        return
    
    proxy_text = f"✅ يعمل عبر بروكسي: {SELECTED_PROXY['hostname']}" if SELECTED_PROXY else "✅ اتصال مباشر (بدون بروكسي)"
    
    await message.reply_text(
        f"👋 **لوحة التحكم**\n"
        f"{proxy_text}\n"
        f"✅ البوت جاهز للعمل",
        reply_markup=main_menu()
    )

async def cb_handler(client, query):
    global is_posting, is_monitoring
    
    if query.from_user.id not in ADMIN_IDS:
        await query.answer("❌ غير مصرح!", show_alert=True)
        return
    
    data = query.data
    user_id = query.from_user.id
    
    if data == "status":
        acc_count = len(USERBOT_CLIENTS)
        target_words_count = len(SETTINGS['target_words'])
        msg_status = "✅ موجودة" if "1" in MESSAGES else "❌ غير موجودة"
        
        status_text = (
            f"📊 **حالة البوت**\n\n"
            f"👤 حسابات اليوزر: {acc_count}\n"
            f"🎯 كلمات المراقبة: {target_words_count}\n"
            f"📝 رسالة الإعلان: {msg_status}\n"
            f"⏱ الفاصل الزمني: {SETTINGS['post_interval']} ثانية\n"
            f"🛡 التشفير: {'✅ مفعل' if SETTINGS.get('encryption') else '❌ معطل'}\n"
            f"🚀 النشر: {'✅ يعمل' if is_posting else '🛑 متوقف'}\n"
            f"🎯 المراقبة: {'✅ تعمل' if is_monitoring else '🛑 متوقفة'}\n"
        )
        await query.message.edit_text(status_text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ عودة", callback_data="back_to_main")]]))

    elif data == "back_to_main":
        proxy_text = f"✅ يعمل عبر بروكسي: {SELECTED_PROXY['hostname']}" if SELECTED_PROXY else "✅ اتصال مباشر (بدون بروكسي)"
        await query.message.edit_text(
            f"👋 **لوحة التحكم**\n{proxy_text}\n✅ البوت جاهز للعمل",
            reply_markup=main_menu()
        )

    elif data == "toggle_post":
        if not USERBOT_CLIENTS:
            await query.answer("❌ أضف حساب يوزر بوت أولاً!", show_alert=True)
            return
        if "1" not in MESSAGES:
            await query.answer("❌ اضبط رسالة الإعلان أولاً!", show_alert=True)
            return
            
        is_posting = not is_posting
        save_data()
        if is_posting:
            asyncio.create_task(fast_poster())
            await query.answer("🚀 تم بدء النشر!")
        else:
            await query.answer("🛑 تم إيقاف النشر.")
        await query.message.edit_reply_markup(reply_markup=main_menu())

    elif data == "toggle_monitor":
        is_monitoring = not is_monitoring
        save_data()
        await query.answer(f"🎯 المراقبة: {'✅ مفعلة' if is_monitoring else '🛑 معطلة'}")
        await query.message.edit_reply_markup(reply_markup=main_menu())

    elif data == "toggle_enc":
        SETTINGS['encryption'] = not SETTINGS.get('encryption', True)
        save_data()
        await query.answer(f"🛡 التشفير: {'✅ مفعل' if SETTINGS['encryption'] else '🛑 معطل'}")
        await query.message.edit_reply_markup(reply_markup=main_menu())

    elif data == "add_account":
        TEMP_DATA[user_id] = "awaiting_phone"
        await query.message.edit_text("📱 أرسل رقم الهاتف مع مفتاح الدولة (مثال: +966500000000):", 
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif data == "del_account":
        if not USERBOT_CLIENTS:
            await query.answer("❌ لا توجد حسابات مضافة!", show_alert=True)
            return
        
        buttons = []
        for phone in USERBOT_CLIENTS.keys():
            buttons.append([InlineKeyboardButton(f"🗑 {phone}", callback_data=f"remove_{phone}")])
        buttons.append([InlineKeyboardButton("⬅️ عودة", callback_data="back_to_main")])
        await query.message.edit_text("اختر الحساب الذي تريد حذفه:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("remove_"):
        phone = data.replace("remove_", "")
        if phone in USERBOT_CLIENTS:
            try:
                await USERBOT_CLIENTS[phone].stop()
            except:
                pass
            USERBOT_CLIENTS.pop(phone)
            USERBOT_SESSIONS_STRINGS.pop(phone, None)
            save_data()
            await query.answer(f"✅ تم حذف الحساب {phone}")
            await query.message.edit_text("✅ تم الحذف بنجاح.", reply_markup=main_menu())

    elif data == "set_msg":
        TEMP_DATA[user_id] = "awaiting_msg"
        await query.message.edit_text("📝 أرسل نص الإعلان الجديد:", 
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif data == "set_time":
        TEMP_DATA[user_id] = "awaiting_time"
        await query.message.edit_text("⏱ أرسل الفاصل الزمني بالثواني (رقم فقط):", 
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif data == "add_target_word":
        TEMP_DATA[user_id] = "awaiting_add_target_word"
        await query.message.edit_text("🎯 أرسل الكلمة التي تريد مراقبتها:", 
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif data == "del_target_word":
        if not SETTINGS['target_words']:
            await query.answer("❌ القائمة فارغة!", show_alert=True)
            return
        
        buttons = []
        for word in SETTINGS['target_words']:
            buttons.append([InlineKeyboardButton(f"➖ {word}", callback_data=f"rm_word_{word}")])
        buttons.append([InlineKeyboardButton("⬅️ عودة", callback_data="back_to_main")])
        await query.message.edit_text("اختر الكلمة لحذفها:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("rm_word_"):
        word = data.replace("rm_word_", "")
        if word in SETTINGS['target_words']:
            SETTINGS['target_words'].remove(word)
            save_data()
            await query.answer(f"✅ تم حذف '{word}'")
            await query.message.edit_text("✅ تم الحذف بنجاح.", reply_markup=main_menu())

    elif data == "set_reply_msg":
        TEMP_DATA[user_id] = "awaiting_reply_msg"
        await query.message.edit_text("💬 أرسل رسالة الرد التلقائي الجديدة:", 
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif data == "clear_replied_users":
        REPLIED_USERS.clear()
        save_data()
        await query.answer("✅ تم مسح قائمة الردود بنجاح.")

    elif data == "cancel_action":
        TEMP_DATA.pop(user_id, None)
        await query.message.edit_text("🛑 تم إلغاء العملية.", reply_markup=main_menu())

    elif data == "view_chats":
        if not USERBOT_CLIENTS:
            await query.answer("❌ لا توجد حسابات مضافة!", show_alert=True)
            return
        
        report = "📢 **المجموعات المشتركة:**\n\n"
        for phone, client in USERBOT_CLIENTS.items():
            try:
                count = 0
                async for dialog in client.get_dialogs():
                    if dialog.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                        count += 1
                report += f"📱 {phone}: {count} مجموعة\n"
            except:
                report += f"📱 {phone}: خطأ في جلب البيانات\n"
        
        await query.message.edit_text(report, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ عودة", callback_data="back_to_main")]]))

async def text_handler(client, message):
    user_id = message.from_user.id
    if user_id not in ADMIN_IDS:
        return
    
    state = TEMP_DATA.get(user_id)
    if not state:
        return

    if state == "awaiting_phone":
        phone = message.text.strip()
        new_client = Client(
            name=f"temp_{user_id}",
            api_id=API_ID,
            api_hash=API_HASH,
            proxy=SELECTED_PROXY,
            in_memory=True
        )
        await new_client.connect()
        try:
            code_info = await new_client.send_code(phone)
            TEMP_DATA[user_id] = {
                "state": "awaiting_code",
                "phone": phone,
                "client": new_client,
                "hash": code_info.phone_code_hash
            }
            await message.reply_text(f"📩 أرسل كود التحقق الذي وصلك لـ {phone}:", 
                                   reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))
        except Exception as e:
            await message.reply_text(f"❌ خطأ: {e}", reply_markup=main_menu())
            await new_client.disconnect()
            TEMP_DATA.pop(user_id, None)

    elif isinstance(state, dict) and state.get("state") == "awaiting_code":
        try:
            await state["client"].sign_in(state["phone"], state["hash"], message.text.strip())
            session_string = await state["client"].export_session_string()
            USERBOT_SESSIONS_STRINGS[state["phone"]] = session_string
            USERBOT_CLIENTS[state["phone"]] = state["client"]
            save_data()
            await message.reply_text("✅ تم تفعيل الحساب بنجاح!", reply_markup=main_menu())
            TEMP_DATA.pop(user_id, None)
        except SessionPasswordNeeded:
            state["state"] = "awaiting_password"
            await message.reply_text("🔐 الحساب محمي بكلمة مرور (التحقق بخطوتين)، أرسلها الآن:", 
                                   reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))
        except (PhoneCodeInvalid, PhoneCodeExpired):
            await message.reply_text("❌ الكود غير صحيح أو انتهت صلاحيته. حاول مرة أخرى.", reply_markup=main_menu())
            await state["client"].stop()
            TEMP_DATA.pop(user_id, None)
        except Exception as e:
            await message.reply_text(f"❌ خطأ في التحقق من الكود: {e}", reply_markup=main_menu())
            await state["client"].stop()
            TEMP_DATA.pop(user_id, None)
    
    elif isinstance(state, dict) and state.get("state") == "awaiting_password":
        try:
            await state["client"].check_password(message.text.strip())
            session_string = await state["client"].export_session_string()
            USERBOT_SESSIONS_STRINGS[state["phone"]] = session_string
            USERBOT_CLIENTS[state["phone"]] = state["client"]
            save_data()
            await message.reply_text("✅ تم تفعيل الحساب بنجاح!", reply_markup=main_menu())
            TEMP_DATA.pop(user_id, None)
        except Exception as e:
            await message.reply_text(f"❌ كلمة مرور خاطئة: {e}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))
    
    elif state == "awaiting_msg":
        MESSAGES["1"] = {'text': message.text}
        save_data()
        TEMP_DATA.pop(user_id, None)
        await message.reply_text("✅ تم حفظ الإعلان بنجاح.", reply_markup=main_menu())
    
    elif state == "awaiting_time":
        try:
            interval = int(message.text.strip())
            if interval < 1:
                await message.reply_text("❌ الرجاء إدخال رقم أكبر من 0.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))
            else:
                SETTINGS['post_interval'] = interval
                save_data()
                TEMP_DATA.pop(user_id, None)
                await message.reply_text(f"✅ تم ضبط الفاصل الزمني على {interval} ثانية.", reply_markup=main_menu())
        except ValueError:
            await message.reply_text("❌ الرجاء إدخال رقم صحيح للفاصل الزمني.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("إلغاء", callback_data="cancel_action")]]))

    elif state == "awaiting_add_target_word":
        word = message.text.strip().lower()
        if word and word not in SETTINGS['target_words']:
            SETTINGS['target_words'].append(word)
            save_data()
            await message.reply_text(f"✅ تم إضافة الكلمة '{word}' إلى قائمة المراقبة.", reply_markup=main_menu())
        else:
            await message.reply_text("❌ الكلمة فارغة أو موجودة بالفعل.", reply_markup=main_menu())
        TEMP_DATA.pop(user_id, None)

    elif state == "awaiting_reply_msg":
        SETTINGS['reply_message'] = message.text
        save_data()
        TEMP_DATA.pop(user_id, None)
        await message.reply_text("✅ تم حفظ رسالة الرد التلقائي بنجاح.", reply_markup=main_menu())

    else:
        await message.reply_text("👋 **لوحة التحكم**\n✅ البوت جاهز للعمل", reply_markup=main_menu())

# --- دالة النشر السريع ---
async def fast_poster():
    global is_posting
    print("🚀 بدء النشر السريع...")
    
    while is_posting:
        if not USERBOT_CLIENTS or "1" not in MESSAGES:
            is_posting = False
            save_data()
            print("🛑 توقف النشر: لا توجد حسابات يوزر بوت أو رسالة إعلان.")
            break
        
        raw_text = MESSAGES["1"]['text']
        
        for phone, user_client in list(USERBOT_CLIENTS.items()):
            if not is_posting:
                break
            try:
                chat_count = 0
                async for dialog in user_client.get_dialogs():
                    if not is_posting:
                        break
                    if dialog.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                        try:
                            encrypted_message = encrypt_text(raw_text)
                            await user_client.send_message(dialog.chat.id, encrypted_message)
                            chat_count += 1
                            print(f"✅ {phone}: تم النشر في {dialog.chat.title} ({dialog.chat.id})")
                            await asyncio.sleep(SETTINGS['post_interval'])
                        except FloodWait as e:
                            print(f"⚠️ {phone}: FloodWait لمدة {e.value} ثانية في {dialog.chat.title}")
                            await asyncio.sleep(e.value + 5)
                        except Exception as e:
                            print(f"❌ {phone}: خطأ في الإرسال إلى {dialog.chat.title}: {e}")
                print(f"✅ {phone}: تم النشر في {chat_count} مجموعة.")
            except Exception as e:
                print(f"❌ خطأ في حساب اليوزر {phone}: {e}")
        await asyncio.sleep(10)
    print("🛑 تم إيقاف عملية النشر السريع.")

# --- دالة حفظ البيانات بشكل دوري ---
async def periodic_save():
    while True:
        await asyncio.sleep(300)  # حفظ كل 5 دقائق
        save_data()
        print("💾 تم حفظ البيانات تلقائياً")

# --- الدالة الرئيسية ---
async def main():
    global SELECTED_PROXY, app
    
    load_data()
    
    # تجربة البروكسيات واختيار أنسب واحد
    SELECTED_PROXY = await create_client_with_proxy()
    
    # إنشاء البوت مع البروكسي المختار
    client_kwargs = {
        "name": "pro_poster_bot",
        "api_id": API_ID,
        "api_hash": API_HASH,
        "bot_token": BOT_TOKEN
    }
    
    if SELECTED_PROXY:
        client_kwargs["proxy"] = SELECTED_PROXY
        proxy_info = f"{SELECTED_PROXY['scheme']}://{SELECTED_PROXY['hostname']}:{SELECTED_PROXY['port']}"
    else:
        proxy_info = "اتصال مباشر (بدون بروكسي)"
    
    app = Client(**client_kwargs)

    # ربط المعالجات بالعميل بعد تهيئته
    @app.on_message(filters.group & filters.text)
    async def monitor_handler_wrapper(client, message):
        await monitor_handler(client, message)
    
    @app.on_message(filters.command("start") & filters.private)
    async def start_cmd_wrapper(client, message):
        await start_cmd(client, message)
    
    @app.on_callback_query()
    async def cb_handler_wrapper(client, query):
        await cb_handler(client, query)
    
    @app.on_message(filters.text & filters.private)
    async def text_handler_wrapper(client, message):
        await text_handler(client, message)
    
    print("="*50)
    print("🚀 بدء تشغيل البوت")
    print("="*50)
    print(f"👤 المشرفين: {ADMIN_IDS}")
    print(f"🌐 الاتصال: {proxy_info}")
    print(f"🎯 الكلمات المستهدفة: {len(SETTINGS['target_words'])}")
    print(f"⏱ الفاصل الزمني للنشر: {SETTINGS['post_interval']} ثانية")
    print(f"🛡 التشفير: {'مفعل' if SETTINGS['encryption'] else 'معطل'}")
    print(f"✅ المراقبة: {'مفعلة' if is_monitoring else 'معطلة'}")
    print(f"🚀 النشر: {'جاري' if is_posting else 'متوقف'}")
    print("="*50)
    
    await app.start()
    
    # بدء مهمة حفظ البيانات الدورية
    asyncio.create_task(periodic_save())
    
    await initialize_userbots()

    print("✅ البوت يعمل الآن!")
    print("📱 أرسل /start للبوت في تيليجرام")
    
    if is_posting:
        asyncio.create_task(fast_poster())

    await idle()
    
    print("\n🛑 جاري إيقاف البوت...")
    for phone, user_client in USERBOT_CLIENTS.items():
        try:
            await user_client.stop()
            print(f"✅ تم إيقاف يوزر بوت {phone}")
        except Exception as e:
            print(f"❌ خطأ في إيقاف يوزر بوت {phone}: {e}")
    await app.stop()
    print("✅ تم إيقاف البوت بنجاح")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 تم إيقاف البوت يدوياً.")
    except Exception as e:
        print(f"\n❌ خطأ فادح في تشغيل البوت: {e}")
        # محاولة إعادة التشغيل بعد خطأ
        print("🔄 جاري إعادة تشغيل البوت...")
        os._exit(1)
