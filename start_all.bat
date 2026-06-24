@echo off
echo ============================================
echo Hospital Agent API Backend - Startup
echo ============================================
echo.

echo Starting FastAPI Server on port 8000...
start "FastAPI Server" cmd /k ".venv\Scripts\activate && python api_server.py"

timeout /t 3 /nobreak > nul

echo.
echo Starting Streamlit Client on port 8501...
start "Streamlit Client" cmd /k ".venv\Scripts\activate && streamlit run streamlit_api_client.py"

echo.
echo ============================================
echo Services Starting...
echo ============================================
echo.
echo FastAPI Server:  http://localhost:8000
echo Swagger UI:      http://localhost:8000/docs
echo Streamlit UI:    http://localhost:8501
echo.
echo Press any key to view logs...
pause > nul
