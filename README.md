# Python Project

## 📦 Требования

Перед началом убедитесь, что у вас установлены:

- Python 3.12+  
- pip  
- Docker  
- Docker Compose  

---

## 🚀 Установка

### 1. Скачать и установить Python

Скачайте Python с официального сайта:

https://www.python.org/downloads/

При установке **обязательно отметьте галочку**:

✅ Add Python to PATH

Проверьте:

```bash
python --version
pip --version
```

---

### 2. Клонировать репозиторий

```bash
git clone <URL_ВАШЕГО_РЕПОЗИТОРИЯ>
cd <НАЗВАНИЕ_ПРОЕКТА>
```

---

### 3. Установить зависимости Python

```bash
pip install -r requirements.txt
```

---

### 4. Запустить Docker Compose

```bash
docker-compose up -d
```

Проверить статус:

```bash
docker-compose ps
```

---

### 5. Запустить Python проект

```bash
python main.py
```

---

## ✅ Готово

Проект запущен.

Если нужно остановить Docker:

```bash
docker-compose down
```

---

## 🛠 Возможные проблемы

### pip не найден

```bash
python -m pip install --upgrade pip
```

### docker-compose не найден

Для новых версий Docker:

```bash
docker compose up -d
```
