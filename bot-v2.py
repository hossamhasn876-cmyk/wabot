import os
import time
import threading
import telebot
from telebot import types
from neonize.client import NewClient
from neonize.events import MessageEv, ConnectedEv

# ==========================================
# ضع التوكن والآيدي بتاعك هنا فقط
BOT_TOKEN = "8246042978:AAEKC8QXEIzd89ofDYxWfNNb7X8LnrqHscc"
ADMIN_ID = 7051990112
# ==========================================

bot = telebot.TeleBot(BOT_TOKEN)
wa_client = None

settings = {
    "active": False,
    "connected": False,
    "phone": "غير مرتبط ❌",
    "mode": "mention",
    "target_group_jid": None,
    "target_group_name": "لم يتم التحديد ❌",
    "reply_text": "أهلاً بك! تم استلام رسالتك وسيتم الرد عليك قريباً.",
    "delay": 3
}

def is_admin(user_id):
    return user_id == ADMIN_ID

def get_main_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    
    btn_connect = types.InlineKeyboardButton("ربط رقم واتساب جديد 📱", callback_data="connect_wa")
    btn_group = types.InlineKeyboardButton("التوجه إلى جروب (بالرابط) 🔗", callback_data="set_group")
    btn_reply = types.InlineKeyboardButton("وضع الـ Reply ✅" if settings["mode"] == "reply" else "وضع الـ Reply", callback_data="mode_reply")
    btn_mention = types.InlineKeyboardButton("منشن لشخص واحد ✅" if settings["mode"] == "mention" else "منشن لشخص واحد", callback_data="mode_mention")
    btn_text = types.InlineKeyboardButton("تعديل نص الرسالة ✏️", callback_data="set_text")
    btn_toggle = types.InlineKeyboardButton("إيقاف البوت 🔴" if settings["active"] else "تشغيل البوت 🟢", callback_data="toggle_bot")
    
    markup.add(btn_connect)
    markup.add(btn_group)
    markup.add(btn_reply, btn_mention)
    markup.add(btn_text)
    markup.add(btn_toggle)
    return markup

@bot.message_handler(commands=['start'])
def send_welcome(message):
    if not is_admin(message.from_user.id):
        return
    
    wa_status = f"متصل ({settings['phone']}) 🟢" if settings["connected"] else "غير متصل 🔴"
    bot_status = "يعمل 🟢" if settings["active"] else "متوقف 🔴"
    mode_name = "منشن لشخص واحد" if settings["mode"] == "mention" else "Reply على الرسالة"
    
    text = (
        f"⚙️ **لوحة التحكم في البوت:**\n\n"
        f"• **حالة الواتساب:** {wa_status}\n"
        f"• **حالة الرد التلقائي:** {bot_status}\n"
        f"• **الجروب المستهدف:** {settings['target_group_name']}\n"
        f"• **طريقة الرد:** {mode_name}\n"
        f"• **نص الرسالة:**\n`{settings['reply_text']}`"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=get_main_keyboard())

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "غير مصرح لك!")
        return

    if call.data == "connect_wa":
        msg = bot.send_message(
            call.message.chat.id,
            "📱 **ابعت رقم الواتساب بكود الدولة بدون علامة +**\n(مثال لمصر: `201012345678`)",
            parse_mode="Markdown"
        )
        bot.register_next_step_handler(msg, start_wa_pairing)

    elif call.data == "set_group":
        if not settings["connected"]:
            bot.answer_callback_query(call.id, "⚠️ اربط رقم الواتساب الأول!", show_alert=True)
            return
        msg = bot.send_message(call.message.chat.id, "🔗 ابعت رابط الجروب دلوقتي:")
        bot.register_next_step_handler(msg, process_group_link)
        
    elif call.data == "mode_reply":
        settings["mode"] = "reply"
        bot.answer_callback_query(call.id, "تم التفعيل: وضع الـ Reply")
        update_menu(call.message)
        
    elif call.data == "mode_mention":
        settings["mode"] = "mention"
        bot.answer_callback_query(call.id, "تم التفعيل: منشن لشخص واحد")
        update_menu(call.message)
        
    elif call.data == "toggle_bot":
        if not settings["connected"] or not settings["target_group_jid"]:
            bot.answer_callback_query(call.id, "⚠️ اربط الواتساب وحدد الجروب الأول!", show_alert=True)
            return
        settings["active"] = not settings["active"]
        bot.answer_callback_query(call.id, "تم تغيير حالة البوت")
        update_menu(call.message)
        
    elif call.data == "set_text":
        msg = bot.send_message(call.message.chat.id, "✍️ ابعت نص الرسالة الجديدة:")
        bot.register_next_step_handler(msg, save_new_text)

def start_wa_pairing(message):
    if not is_admin(message.from_user.id):
        return
    
    phone = message.text.strip().replace("+", "").replace(" ", "")
    if not phone.isdigit():
        bot.send_message(message.chat.id, "❌ الرقم غير صحيح، ابعت أرقام فقط بكود الدولة.")
        return

    bot.send_message(message.chat.id, "⏳ جاري تجهيز جلسة جديدة وطلب كود الربط...")
    threading.Thread(target=run_whatsapp_client, args=(phone, message.chat.id)).start()

def run_whatsapp_client(phone, chat_id):
    global wa_client
    try:
        if wa_client:
            try:
                wa_client.disconnect()
            except:
                pass
        if os.path.exists("whatsapp_session.sqlite3"):
            os.remove("whatsapp_session.sqlite3")

        wa_client = NewClient("whatsapp_session.sqlite3")

        @wa_client.event(ConnectedEv)
        def on_connected(client: NewClient, event: ConnectedEv):
            settings["connected"] = True
            settings["phone"] = phone
            bot.send_message(chat_id, f"✅ **تم ربط الرقم `{phone}` بنجاح!**\nتقدر تحدد الجروب وتشغل البوت دلوقتي.", parse_mode="Markdown")

        @wa_client.event(MessageEv)
        def on_message(client: NewClient, message: MessageEv):
            if message.Info.MessageSource.IsFromMe or not settings["active"]:
                return
            chat_jid = message.Info.MessageSource.Chat
            if not settings["target_group_jid"] or chat_jid.User != settings["target_group_jid"].User:
                return

            sender_jid = message.Info.MessageSource.Sender
            time.sleep(settings["delay"])

            if settings["mode"] == "reply":
                client.reply_message(settings["reply_text"], message)
            elif settings["mode"] == "mention":
                sender_number = sender_jid.User
                mention_text = f"@{sender_number} {settings['reply_text']}"
                client.send_message(chat_jid, mention_text, mentions_jid=[sender_jid])

        code = wa_client.PairPhone(phone, show_push_notification=True)
        bot.send_message(
            chat_id,
            f"🔑 **كود الربط الخاص بك هو:**\n`{code}`\n\nافتح واتساب -> الأجهزة المرتبطة -> ربط برقم الهاتف، واكتب الكود ده بسرعة.",
            parse_mode="Markdown"
        )
        wa_client.connect()

    except Exception as e:
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء الربط:\n`{e}`", parse_mode="Markdown")

def process_group_link(message):
    if not is_admin(message.from_user.id):
        return
    link = message.text.strip()
    if "chat.whatsapp.com/" not in link:
        bot.send_message(message.chat.id, "❌ الرابط غير صحيح. لازم يبدأ بـ https://chat.whatsapp.com/")
        return

    invite_code = link.split("chat.whatsapp.com/")[-1].split("?")[0].strip()
    try:
        group_info = wa_client.get_group_info_from_link(invite_code)
        settings["target_group_jid"] = group_info.JID
        settings["target_group_name"] = group_info.GroupName.Name
        bot.send_message(message.chat.id, f"✅ تم تحديد الجروب: **{settings['target_group_name']}**", parse_mode="Markdown")
        send_welcome(message)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ مقدرتش أوصل للجروب. تأكد إن رقمك جوه الجروب.\nالخطأ: {e}")

def save_new_text(message):
    if not is_admin(message.from_user.id):
        return
    settings["reply_text"] = message.text
    bot.send_message(message.chat.id, "✅ تم حفظ نص الرسالة!")
    send_welcome(message)

def update_menu(message):
    wa_status = f"متصل ({settings['phone']}) 🟢" if settings["connected"] else "غير متصل 🔴"
    bot_status = "يعمل 🟢" if settings["active"] else "متوقف 🔴"
    mode_name = "منشن لشخص واحد" if settings["mode"] == "mention" else "Reply على الرسالة"
    text = (
        f"⚙️ **لوحة التحكم في البوت:**\n\n"
        f"• **حالة الواتساب:** {wa_status}\n"
        f"• **حالة الرد التلقائي:** {bot_status}\n"
        f"• **الجروب المستهدف:** {settings['target_group_name']}\n"
        f"• **طريقة الرد:** {mode_name}\n"
        f"• **نص الرسالة:**\n`{settings['reply_text']}`"
    )
    bot.edit_message_text(text, message.chat.id, message.message_id, parse_mode="Markdown", reply_markup=get_main_keyboard())

if __name__ == "__main__":
    print("جاري تشغيل بوت تليجرام...")
    bot.infinity_polling()
