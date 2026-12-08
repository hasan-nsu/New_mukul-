# নিউ মুকুল ইলেকট্রনিক্স — Shop App Setup Guide

This app runs on **Streamlit Community Cloud** (free) and saves everything in **two Google Sheets**
(one per shop). It takes about 45–60 minutes to set up once.

You can try it first in **demo mode** without setting anything up (step 0).

---

## 0. Try it on your own computer (demo mode)

```bash
pip install -r requirements.txt
streamlit run app.py
```

It opens in the browser. Every password is **1234** in demo mode. Data is saved in a local
`demo_data` folder, not in Google Sheets. Delete that folder to start the demo fresh.

---

## 1. Make two empty Google Sheets

1. Go to <https://sheets.google.com> and create a blank sheet named
   **নিউ মুকুল — মূল দোকান**.
2. Create another one named **নিউ মুকুল — শাকিবের দোকান**.
3. For each sheet, copy its **ID** from the address bar. It's the long part between `/d/` and `/edit`:
   `https://docs.google.com/spreadsheets/d/`**`1AbC...xyz`**`/edit`

You don't need to create any tabs. The app creates all tabs and Bangla headers the first time it runs.

## 2. Create a Google "robot" account (service account)

This lets the app write to your sheets without your Google password.

1. Go to <https://console.cloud.google.com> and create a new project (e.g. `new-mukul`).
2. Go to **APIs & Services → Library**, then search for and **Enable** both **Google Sheets API** and **Google Drive API**.
3. Go to **APIs & Services → Credentials → Create credentials → Service account**. Give it a name and press Done.
4. Open the service account, go to **Keys → Add key → Create new key → JSON**. A `.json` file downloads.
   **Keep this file secret.** Anyone with it can edit your sheets.
5. Copy the service account's email (looks like `something@new-mukul.iam.gserviceaccount.com`).

## 3. Share both sheets with the robot

In each Google Sheet, click **Share**, paste the service account email, choose **Editor**, and untick
"Notify people". Don't share the sheets with staff. They only use the app.

## 4. Make the three passwords

On a computer with Python:

```bash
pip install bcrypt
python tools/make_password_hash.py
```

Run it three times, once each for Matin, Arif and Shakib. Use passwords that are hard to guess
(at least 6 characters, not phone numbers). Keep the printed `password_hash = "..."` lines.

## 5. Put the code on GitHub (private)

1. Create a free account at <https://github.com> and a **private** repository, e.g. `new-mukul-app`.
2. Upload all files from this folder (**Add file → Upload files**).
   Do **not** upload the JSON key or any `secrets.toml`. The `.gitignore` file already blocks them.

## 6. Deploy on Streamlit Community Cloud

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app**, pick your repository, set the main file to `app.py`.
3. Open **Advanced settings → Secrets** and paste the contents of
   `.streamlit/secrets.toml.example`, then fill in:
   - the two `sheet_id` values (step 1)
   - the three `password_hash` values (step 4)
   - the `[gcp_service_account]` part: open the JSON key file and copy each value across
     (`private_key` must stay on one line with the `\n` in it, exactly as in the file)
4. Click **Deploy**. After a minute you get a link like `https://new-mukul.streamlit.app`.
5. Open it on the shop laptop and on phones, then **bookmark it / "Add to Home screen"**.

When the app first opens, it fills both Google Sheets with their tabs.

> If anything fails, the app shows "Cannot reach Google Sheets". Usually the sheet isn't shared
> with the service account email, or a `sheet_id` is wrong.

---

## 7. First day: set up the data (as Matin / admin)

1. **🗂️ পণ্য → ➕ নতুন পণ্য**: add every product (type, brand and size buttons, price).
   You can also type many products at once straight into the **পণ্য** tab of the main-shop Google
   Sheet. Give each row a new `আইডি` such as `PR-0101`, `PR-0102`… (never reuse one), and put
   `হ্যাঁ` in the `চালু` column. Rows without an ID are ignored.
2. **🗂️ পণ্য → 🔢 স্টক গণনা**: enter the real shelf count of every product (the opening stock).
   Do it for both shops (switch shop in the left sidebar).
3. **👥 ক্রেতা ও বাকি**: add every customer and regular buyer who owes money, then use
   **📝 পুরনো বাকি** to carry over their balance from the paper khata.
   Do the same for suppliers you owe, on **🚚 সাপ্লায়ার**.

Then staff can start entering sales. Keep the paper khata alongside it for the first 2–3 weeks and
compare the two at closing.

---

## How it's organised

| Who | Sees |
|---|---|
| **মো. আব্দুল মতিন** (admin) | Both shops (switch in the sidebar), any date, 📊 Dashboard, ⚙️ Admin, buying prices and profit, can change or delete saved sales, old balances, stock count |
| **আরিফ** | Main shop only, today only |
| **শাকিব** | Shakib's shop only, today only |

**Pages:** 🧾 দিনের বিল · 👥 ক্রেতা ও বাকি · 📦 স্টক ইন (নতুন স্টক + স্টকের খাতা) · ⚠️ পেমেন্ট সমস্যা · 🗂️ পণ্য · 🌙 দিন শেষ · (admin) 📋 হিসাবের খাতা · 📊 ড্যাশবোর্ড · ⚙️ অ্যাডমিন

**The day bill.** All sales of the day go into one bill. Each item is saved to Google Sheets the
moment it is added or changed (the "খসড়া নিজে থেকেই রাখা হচ্ছে" badge), so nothing is lost if the
page closes. In the evening, **দিনের বিল সেভ করুন** locks the day: after that only Matin can change
those items. Anyone can still turn ⚠ off when a payment problem is solved.

**Money from a regular buyer without saying what for.** Use 💰 টাকা জমা নিন on their khata. The
app applies it to their oldest dues first (old khata balance, then the oldest ⚠ items). Fully covered
items show "✓ শোধ — টাকা জমা থেকে" and leave the payment issue list; a part-covered item shows how
much is still left. Extra money becomes an advance (অগ্রিম) for their next ⚠ items.

**Turning ⚠ off** always asks "বাকি ৳… পেয়েছেন?". Yes records only what is still due on that item
as money received today (never the whole price again if part was already paid). If it was a mistake,
tap the green ✓ and turn ⚠ on again: the automatic payment is cancelled. On the পেমেন্ট সমস্যা page,
💰 next to an item records a part payment (useful for normal customers, who have no khata).

**📋 হিসাবের খাতা (Matin only).** Pick any date to see every sale or every stock-in of that day.
Change quantity, price/cost, ⚠ or notes, delete an item, or add something that was forgotten that day.
Stock, khatas, payment issues, closing and dashboard all follow automatically. Every change is in the
change log. The স্টক ইন page also has a date box, so anyone can enter yesterday's stock.

**📄 PDF of a date.** On হিসাবের খাতা, the **📄 PDF ডাউনলোড** button makes an A4 PDF of the chosen date: sales with ⚠ status (paid / part paid / due), "who bought what", stock in with buying prices, and expenses. It is made only when you press the button. Because it shows buying prices, it is on the owner-only page. Bangla letters are joined correctly using the Noto Sans Bengali font in `static/fonts` (free licence, see `static/FONT-LICENSE.txt`); the extra packages `fpdf2` and `uharfbuzz` are in `requirements.txt`, so Streamlit Cloud installs them by itself.

**💰 Money received.** Every time money comes in for dues (old dues, a ⚠ item paid, a part payment) it is listed by name with what it was for and the comment that was typed or spoken. You see it on **দিন শেষ** ("আজ কে কত টাকা দিল"), on **হিসাবের খাতা → 💰 টাকা জমা** (where Matin can also add a forgotten payment for any date, or remove a wrong one), in both PDFs, and the comment shows under the item in the khata. A ⚠ item that is marked and paid on the **same day** is simply a paid sale, so it counts in "আজকের বিক্রিতে টাকা পাওয়া", not in this list.

**🌙 Closing PDF.** On দিন শেষ, **📄 দিন শেষের PDF** downloads the day: cash box, the count, who paid, sales by customer and expenses.

**⚠ = not paid / payment problem.** The item still counts as a sale, but its amount is a due until
⚠ is turned off. For a regular buyer it is part of their khata. Turning ⚠ off on any page
(day bill, khata, payment issue page) solves it everywhere, and that money counts in the cash box
on the day it was solved.

**Google Sheets.** Main shop sheet = products list + main shop records. Shakib's sheet = only his shop.
The **বিক্রি** tab has one row per sold item.
- ✅ You may edit the **পণ্য** (products) tab by hand.
- 🔒 Don't edit the other tabs by hand. Fix sales in the app; cancel other mistakes in ⚙️ Admin.
  Nothing is ever deleted (a removed item is only marked "মুছে ফেলা").
- ⭐ **বর্তমান স্টক / বাকির হিসাব / দৈনিক হিসাব**: summary tabs, refreshed at every day-bill save
  and day closing (or with the 🔄 button on the dashboard).

**🎤 Voice in note boxes.** Every note box has a microphone button. Tap it, speak (Bangla, or English
when the app is switched to English), and the words are written into the box and saved. It works in
Chrome or Edge (laptop and Android), needs the internet, and asks once for microphone permission.
Check the text after speaking: shop noise can cause mistakes.

**Shakib's shop and the main shop.** On the main shop, "শাকিবের দোকান" is a buyer in the customer
dropdown. In Shakib's app, "মূল দোকান" is a supplier, so he can record what he received as stock in.
The dashboard doesn't count goods given to Shakib twice in total sales.

## Security

- Each person has their own password, stored only as a scrambled hash.
- 5 wrong passwords lock that login for 15 minutes.
- Automatic logout after 30 minutes without use.
- Staff can't see buying prices or profit, can't cancel entries, and can't see the other shop.
- Every save records who did it and when. Cancellations and changes go in the **পরিবর্তন** (change log) tab.
- Text typed into the app is saved as plain text, so it can never become a formula in Google Sheets.

**Change a password:** run `python tools/make_password_hash.py`, then replace that person's
`password_hash` in Streamlit Cloud **Settings → Secrets** and save. The app restarts by itself.

**Add a new staff member:** add a new `[users.name]` block in Secrets with `role = "staff"` and
`shop = "shop1"` or `"shop2"`.

## Internet problems

- The app only shows the green **"সেভ হয়েছে"** after Google confirms the save.
  No green message means not saved.
- If a save fails, the red message appears and **everything typed stays on screen**. Press Save again
  when the internet is back. The app checks first, so a sale is never saved twice.
- If the internet is down for a long time, write on paper and enter it later.

---

## স্টাফদের জন্য — প্রতিদিনের কাজ (Daily use for staff)

1. **দিনের বিল:** পণ্যের বাটন চাপুন, অথবা খোঁজার ঘরে লিখুন (বাংলা বা ইংরেজি) → ↑ ↓ দিয়ে বাছুন → Enter।
   - কার্সর নিজে থেকেই দামের ঘরে যাবে। দাম লিখে **Enter** চাপলে আবার খোঁজার ঘরে ফিরে যাবে।
   - পরিমাণ বদলাতে **− / +** চাপুন। একই পণ্য আবার চাপলে নতুন লাইন হবে (দাম আলাদা হতে পারে)।
   - রিটেইলার নিলে উপরের **"কার কাছে বিক্রি?"** থেকে তার নাম বাছুন। পরের সব পণ্য তার নামে যাবে।
   - টাকা না দিলে বা সমস্যা থাকলে পণ্যের পাশে **⚠** চাপুন, আর নোটে লিখুন।
   - দাম কেনা দামের চেয়ে কম হলে লাল হয়ে যাবে — ভুল হলে ঠিক করুন।
   - রাতে সব শেষে **✅ দিনের বিল সেভ করুন**।
2. **ক্রেতা ও বাকি:** নাম চাপুন → তারিখ অনুযায়ী খাতা (নতুনটা উপরে)। টাকা দিলে **💰 টাকা জমা নিন**।
3. **স্টক ইন:** মাল এলে "কার কাছ থেকে কেনা?" বাছুন → পণ্য চাপুন → কেনা দাম লিখুন → **✅ স্টক সেভ করুন** (স্টক বাড়বে)।
   আগের সব স্টক ইন, কত দিয়েছি, কত বাকি: **স্টক ইন → 📒 স্টকের খাতা**। সাপ্লায়ারকে টাকা দিলে সেখানে **💰 টাকা দিন**।
   নোটের ঘরে 🎤 চেপে বলেও লিখতে পারেন।
4. **পেমেন্ট সমস্যা:** সমস্যা মিটে গেলে ⚠ বন্ধ করুন।
5. **দিন শেষ:** খরচ লিখুন → বাক্সের টাকা গুনে লিখুন → **🌙 দিন শেষ সেভ করুন**।

**সবুজ ✅ দেখলে = সেভ হয়েছে। লাল ❌ দেখলে = হয়নি, আবার চেষ্টা করুন।**
