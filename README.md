# InterviewPro AI

AI-powered and human-to-human interview platform. Django/DRF/Channels/Celery backend, React/Vite/Tailwind frontend.

## Phase 1 quick start (Windows PowerShell)

```powershell
Copy-Item .env.example .env
docker compose up -d

cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py createsuperuser
python manage.py runserver
```

Celery (second terminal, from backend/): `celery -A config worker -l info --pool=solo`

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Checks: http://localhost:8000/api/v1/health/ , http://localhost:8000/api/v1/docs/ , http://localhost:5173
