# 🚀 Meeting Tracker

> A full-stack meeting tracker with a React web frontend, FastAPI backend, and optional React Native mobile app. The application records meeting audio, processes recordings, and supports AI-powered transcription and meeting analysis.

---

## 📋 Prerequisites

Make sure you have the following installed on your machine:

- **Python** (3.8 or higher)
- **Node.js** (16 or higher) and **npm**
- **ngrok** (optional, for exposing the frontend to the internet and testing across multiple devices)
- **Android Studio / Android SDK** (optional, for React Native Android development)
---

## 🛠️ Setup & Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd meeting-tracker
```

---

### 2. Backend Setup

Open a terminal and run:

```bash
# Navigate to backend folder
cd backend

# Create and activate a virtual environment
python -m venv venv

# Windows
venv\\Scripts\\activate

# macOS / Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create a .env file in the backend folder
# Add your Gemini API key and any other required environment variables.

# Start the backend server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

> ✅ The backend will be available at `http://localhost:8000`

---

### 3. Frontend (Web) Setup

Open a **new terminal**:

```bash
# Navigate to frontend folder
cd frontend

# Install dependencies
npm install

# Start the development server
npm run dev
```

> ✅ The web app will be available at `http://localhost:5173`

---

### 4. Test with ngrok (Optional)

If you want to test the app on multiple devices (for example, a mobile phone) or share it with others:

```bash
# Install ngrok
# Download from: https://ngrok.com/download

# Or install via package manager:
# On Windows (Chocolatey)
choco install ngrok

# On macOS (Homebrew)
brew install ngrok

# On Linux (Snap)
snap install ngrok

# Authenticate with your ngrok account
ngrok config add-authtoken YOUR_NGROK_AUTH_TOKEN

# Expose the frontend
cd /meeting-tracker
ngrok http 5173
```

> ✅ Copy the **Forwarding URL** (for example, `https://xxxx.ngrok.io`) and use it to access the web app from other devices.

> ⚠️ If your frontend needs to communicate with the backend from an external device, make sure the frontend's API/WebSocket configuration points to a backend URL that is also reachable from that device.

---

### 5. Mobile App (React Native)

To run the mobile app alongside the web frontend:

```bash
cd frontend-mobile

# Install dependencies
npm install
```

#### Android

```bash
npx react-native run-android
```

#### iOS (macOS only)

```bash
cd ios
pod install
cd ..

npx react-native run-ios
```

> ⚠️ Update `API_URL` and `WS_URL` in the mobile app so they point to your backend. For testing on a physical device, use ngrok or your PC's local IP address rather than `localhost`.

---

## 🔧 Environment Variables

Create a `.env` file inside the `backend/` folder.

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | Your Gemini API key for AI features |
| `DATABASE_URL` | ❌ Optional | PostgreSQL connection string. Defaults to SQLite if not provided |
| `API_URL` | ❌ Optional | Backend URL used by the frontend |
| `WS_URL` | ❌ Optional | WebSocket URL used by the frontend/mobile app |

Example:

```env
GEMINI_API_KEY=your_gemini_api_key_here
DATABASE_URL=postgresql://user:pass@localhost:5432/meetings
API_URL=http://localhost:8000
WS_URL=ws://localhost:8000
```

> **Note:** Do not commit your `.env` file or API keys to Git.

---

## 🗂️ Project Structure

```text
meeting-tracker/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routes
│   │   ├── models/           # SQLAlchemy models
│   │   ├── services/         # Business logic, VAD, transcription, LLM, audio processing
│   │   ├── routes/            # API endpoints
│   │   ├── main.py            # Application entry point
│   │   └── database.py        # Database connection
│   ├── uploads/               # Audio file storage
│   ├── requirements.txt
│   └── .env
├── frontend/
│   ├── src/
│   │   ├── components/        # React components
│   │   ├── hooks/             # Custom React hooks (e.g. useAudioRecorder)
│   │   ├── pages/             # Page components
│   │   ├── services/          # API clients
│   │   └── types/             # TypeScript types
│   ├── package.json
│   └── vite.config.ts
├── frontend-mobile/           # React Native app (optional)
│   ├── android/
│   ├── ios/
│   └── src/
└── README.md
```

---

## ▶️ Running the Application

Once the backend and frontend are running:

1. Start the **FastAPI backend** on port `8000`.
2. Start the **React/Vite frontend** on port `5173`.
3. Open `http://localhost:5173` in your browser.
4. Create or join a meeting room.
5. Allow microphone access when prompted.
6. For multi-device testing, expose the required services using ngrok or your local network IP.
7. Use the mobile app if you want to test the React Native client.

---

## 🧪 Development Notes

### Backend

The backend uses:

- **FastAPI** for the API server.
- **SQLAlchemy** for database models and persistence.
- **SQLite** by default, with PostgreSQL support through `DATABASE_URL`.
- **Alembic** for database migrations.
- AI services for transcription and meeting processing.

### Frontend

The web frontend uses:

- **React**
- **TypeScript**
- **Vite**
- Custom hooks for microphone recording and audio processing.
- WebSockets for real-time room/participant communication.

### Mobile

The mobile client uses:

- **React Native**
- Native Android/iOS tooling.
- The same backend API and WebSocket infrastructure as the web client.

---

## 🔐 Security

- Never commit `.env` files containing API keys or secrets.
- Use environment variables for sensitive configuration.
- Do not expose development API keys publicly.
- When using ngrok, only expose the services that are necessary for testing.
- In production, use HTTPS/WSS and proper authentication/authorization.

---

## 📌 Common Development URLs

| Service | URL |
|---|---|
| Web frontend | `http://localhost:5173` |
| FastAPI backend | `http://localhost:8000` |
| FastAPI API documentation | `http://localhost:8000/docs` |

---

## 📄 License

Add your project's license information here.

---

## 👨‍💻 Author

**Raed Joumaa**

Replace the repository URL, environment variables, and license information with the values specific to your deployment before publishing the README.
