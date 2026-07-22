#!/bin/bash
# Скрипт установки Mercari Watcher Bot на Debian 13 VPS

set -e

echo "=== Установка Mercari Watcher Bot ==="

# 1. Обновление системы
echo "Обновление системы..."
sudo apt update && sudo apt upgrade -y

# 2. Установка Python и зависимостей
echo "Установка Python и зависимостей..."
sudo apt install -y python3 python3-pip python3-venv python3-dev

# 3. Установка зависимостей для Playwright
echo "Установка зависимостей для Playwright..."
sudo apt install -y wget gnupg2 ca-certificates fonts-liberation libasound2 libatk-bridge2.0-0 libatk1.0-0 libc6 libcairo2 libcups2 libdbus-1-3 libexpat1 libfontconfig1 libgbm1 libgcc1 libglib2.0-0 libgtk-3-0 libnspr4 libnss3 libpango-1.0-0 libpangocairo-1.0-0 libstdc++6 libx11-6 libx11-xcb1 libxcb1 libxcomposite1 libxcursor1 libxdamage1 libxext6 libxfixes3 libxi6 libxrandr2 libxrender1 libxss1 libxtst6 lsb-release xdg-utils libu2f-udev libvulkan1

# 4. Создание пользователя (опционально)
if ! id -u botuser &>/dev/null; then
    echo "Создание пользователя botuser..."
    sudo useradd -m -s /bin/bash botuser
fi

# 5. Переключение на пользователя
echo "Переключение на пользователя botuser..."
cd /home/botuser

# 6. Клонирование/копирование проекта (нужно выполнить вручную)
echo "Пожалуйста, скопируйте файлы проекта в /home/botuser/mecr/"
echo "Например: git clone <repo> mecr или scp -r ..."

# 7. Создание виртуального окружения
echo "Создание виртуального окружения..."
sudo -u botuser python3 -m venv /home/botuser/mecr/venv

# 8. Установка Python-зависимостей
echo "Установка Python-зависимостей..."
sudo -u botuser /home/botuser/mecr/venv/bin/pip install -r /home/botuser/mecr/requirements.txt

# 9. Установка браузеров Playwright
echo "Установка браузеров Playwright..."
sudo -u botuser /home/botuser/mecr/venv/bin/playwright install chromium
sudo -u botuser /home/botuser/mecr/venv/bin/playwright install-deps chromium

# 10. Настройка .env
echo "Создание .env файла..."
if [ ! -f /home/botuser/mecr/.env ]; then
    sudo -u botuser cp /home/botuser/mecr/.env.example /home/botuser/mecr/.env
    echo "Пожалуйста, отредактируйте /home/botuser/mecr/.env и добавьте ваш TELEGRAM_TOKEN"
fi

# 11. Установка systemd-сервиса
echo "Установка systemd-сервиса..."
sudo cp /home/botuser/mecr/mercari-watcher.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable mercari-watcher

echo "=== Установка завершена ==="
echo "Для запуска выполните: sudo systemctl start mercari-watcher"
echo "Для просмотра логов: sudo journalctl -u mercari-watcher -f"