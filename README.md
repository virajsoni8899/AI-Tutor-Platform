# AI Tutor Platform

An intelligent, voice-enabled AI tutoring platform that provides personalized learning experiences for students from Class 6 to Class 12. Built with FastAPI, React, and LangChain, featuring real-time streaming chat, voice interactions, and avatar support.

## 🌟 Features

- **Intelligent Class-Based Tutoring**: Automatically routes questions to appropriate class levels (Class 6-12) based on content
- **Real-Time Streaming Chat**: WebSocket-based streaming responses for instant feedback
- **Voice-Enabled Interactions**: 
  - Text-to-Speech (TTS) using Google Cloud Text-to-Speech
  - Speech-to-Text (STT) using OpenAI Whisper
  - Multiple voice presets (US, UK, Indian accents)
- **Structured Responses**: AI provides well-formatted answers with summaries, steps, and examples
- **User Authentication**: Secure JWT-based authentication system
- **Avatar Support**: Ready for virtual avatar integration via WebGL
- **Dashboard**: User-friendly interface for managing learning sessions
- **Profile Management**: User profile customization and settings

## 🛠️ Tech Stack

### Backend
- **FastAPI**: Modern, fast web framework for building APIs
- **LangChain & LangGraph**: AI agent orchestration and workflow management
- **Google Gemini / OpenAI**: LLM providers for intelligent tutoring
- **SQLAlchemy**: Database ORM
- **SQLite**: Lightweight database
- **WebSockets**: Real-time bidirectional communication
- **Google Cloud Text-to-Speech**: High-quality voice synthesis
- **OpenAI Whisper**: Speech recognition

### Frontend
- **React 19**: Modern UI library
- **Vite**: Fast build tool and dev server
- **React Router**: Client-side routing
- **Axios**: HTTP client for API calls
- **WebSocket API**: Real-time communication

## 📋 Prerequisites

- Python 3.8+ 
- Node.js 16+ and npm
- FFmpeg (for audio processing)
- Google Cloud account (for TTS) - Optional
- OpenAI API key (for STT) - Optional
- Google API key or OpenAI API key (for LLM)

## 🚀 Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/ai-tutor-platform.git
cd ai-tutor-platform
```

### 2. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create a virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create a .env file in the backend directory
cp .env.example .env  # If you have an example file
# Or create manually with the following variables:
```

#### Backend Environment Variables

Create a `.env` file in the `backend/` directory:

```env
# JWT Configuration
SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Database
DATABASE_URL=sqlite:///./app.db

# LLM Configuration (choose one)
LLM_PROVIDER=google  # or "openai"
GOOGLE_API_KEY=your-google-api-key
GEMINI_MODEL=gemini-1.5-flash
# OR
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.2

# Google Cloud TTS (Optional but recommended)
GOOGLE_APPLICATION_CREDENTIALS=./keys/your-service-account-key.json

# Tavily API (Optional, for web search)
TAVILY_API_KEY=your-tavily-api-key

# Timezone
DEFAULT_TZ=Asia/Kolkata
```

#### Google Cloud TTS Setup (Optional)

1. Create a Google Cloud project
2. Enable the Text-to-Speech API
3. Create a service account and download the JSON key
4. Place the JSON file in `backend/keys/` directory
5. Set `GOOGLE_APPLICATION_CREDENTIALS` in your `.env` file

### 3. Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Create a .env file (optional)
# VITE_API_URL=http://localhost:8000
# VITE_AVATAR_URL=/WebGL/index.html
```

### 4. FFmpeg Installation

#### Windows
```bash
# Using winget
winget install ffmpeg

# Or download from https://ffmpeg.org/download.html
```

#### macOS
```bash
brew install ffmpeg
```

#### Linux
```bash
sudo apt-get install ffmpeg  # Ubuntu/Debian
sudo yum install ffmpeg      # CentOS/RHEL
```

## 🏃 Running the Application

### Start Backend Server

```bash
# From the backend directory
cd backend
python -m uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`
API documentation: `http://localhost:8000/docs`

### Start Frontend Development Server

```bash
# From the frontend directory
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:5173`

## 📁 Project Structure

```
ai-tutor-platform/
├── backend/
│   ├── agent/
│   │   ├── class_agent.py      # Class-specific agent builder
│   │   ├── graph.py            # LangGraph workflow
│   │   ├── output_schema.py    # Response schema definitions
│   │   ├── speech.py           # TTS/STT functions
│   │   └── tools.py            # Agent tools (calculator, etc.)
│   ├── auth/
│   │   ├── models.py           # User models
│   │   ├── routes.py           # Authentication endpoints
│   │   ├── schemas.py          # Pydantic schemas
│   │   └── utils.py            # JWT utilities
│   ├── routes/
│   │   ├── chat_ws.py          # WebSocket chat endpoint
│   │   └── stt.py              # Speech-to-text endpoint
│   ├── static/
│   │   └── audio/              # Generated audio files
│   ├── keys/                   # API keys (gitignored)
│   ├── config.py               # Configuration
│   ├── database.py             # Database setup
│   ├── main.py                 # FastAPI application
│   └── models_messages.py      # Message models
├── frontend/
│   ├── src/
│   │   ├── api/                # API client
│   │   ├── components/         # React components
│   │   ├── context/            # React context (Auth)
│   │   ├── pages/              # Page components
│   │   └── ui/                 # UI components
│   ├── public/
│   │   └── WebGL/              # Avatar WebGL build
│   └── package.json
└── README.md
```

## 🔑 API Endpoints

### Authentication
- `POST /auth/signup` - User registration
- `POST /auth/signin` - User login
- `GET /auth/me` - Get current user

### Chat
- `WS /agent/chat` - WebSocket endpoint for streaming chat
- `POST /agent/stt` - Speech-to-text conversion

### Health
- `GET /health` - Health check endpoint

## 🎯 Usage

1. **Sign Up**: Create a new account or sign in
2. **Select Class**: Choose your class level (Class 6-12)
3. **Start Chatting**: Ask questions and receive AI-powered responses
4. **Voice Interaction**: Use the microphone to speak your questions
5. **Listen to Responses**: AI responses are converted to speech automatically

## 🔒 Security

- JWT-based authentication
- Password hashing with bcrypt
- CORS protection
- Environment variables for sensitive data
- API keys stored securely

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- LangChain and LangGraph for AI orchestration
- FastAPI for the excellent web framework
- React team for the amazing UI library
- Google Cloud and OpenAI for AI services

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

**Note**: Make sure to keep your API keys secure and never commit them to version control. Use environment variables and `.gitignore` to protect sensitive information.

