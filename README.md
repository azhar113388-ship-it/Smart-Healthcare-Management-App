# Smart Healthcare Management App

Streamlit + SQLite + Groq AI.

## Features
Login, Dashboard, Patients, Doctors, Appointments (double booking band),
Medical Records and Vitals, Billing, AI Assistant, Backup/Restore.

## Files
| File | Kaam |
|---|---|
| `app.py` | Main app (screens) |
| `database.py` | SQLite database |
| `groq_ai.py` | **Groq API ka alag hissa** |
| `requirements.txt` | Libraries |
| `secrets_example.toml` | Secrets ka namoona |
| `.gitignore` | Secrets aur database ko GitHub se bahar rakhta hai |

## 1. Groq API key
console.groq.com par account banayen, "API Keys" mein nayi key banayen aur copy karein.

## 2. GitHub par upload
1. github.com par **New repository** banayen (naam: `smart-healthcare-app`).
2. **Add file > Upload files** dabayen.
3. ZIP ko extract karke andar ki files drag karein (ZIP khud upload na karein).
4. **Commit changes** dabayen.

## 3. Streamlit par deploy
1. share.streamlit.io par GitHub se sign in karein.
2. **Create app** dabayen, apni repository aur branch `main` chunein.
3. Main file path: `app.py`
4. **Advanced settings > Secrets** mein yeh paste karein (apni values ke saath):

```toml
GROQ_API_KEY = "gsk_..."
APP_PASSWORD = "apna-mazboot-password"
```
5. **Deploy** dabayen.

## Computer par chalana (optional)
`.streamlit` folder banayen, us mein `secrets.toml` (namoone jaisi) rakhein, phir:

```
pip install -r requirements.txt
streamlit run app.py
```

## Zaroori baatein
- Yeh learning/demo project hai. Asli mareezon ka data na daalein: is mein alag users/roles,
  encryption aur audit log nahi hain.
- Streamlit Cloud par SQLite data restart par mit sakta hai. **Backup** page use karein,
  ya permanent use ke liye online database lagayen.
- Groq apne models aur free limits badalta rehta hai. Model band ho to Secrets mein
  `GROQ_MODEL` badlein.
- AI ka jawab medical mashwara nahi hai.
