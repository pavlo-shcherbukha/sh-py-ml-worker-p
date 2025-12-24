# Використовуємо оптимізований базовий образ Python
FROM shimg-yolo-base:latest

# Встановлення робочої директорії
WORKDIR /app

# Копіювання файлу залежностей
COPY requirements.txt .

# Встановлення Python-залежностей.
# Зверніть увагу на "opencv-python-headless"!
RUN pip install --no-cache-dir -r requirements.txt

# Копіювання коду програми
COPY . .

# Визначення змінної середовища, якщо потрібно (наприклад, для Azure)
ENV PYTHONUNBUFFERED 1

# Визначення порту (якщо потрібно для веб-сервера)
# EXPOSE 8080

# Команда для запуску вашого додатку (наприклад, Gunicorn, Uvicorn, або просто python)
CMD ["python", "img_runner.py"]