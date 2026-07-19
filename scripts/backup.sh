#!/bin/sh
# Дамп бази з docker-compose у файл backups/osa_РРРР-ММ-ДД_ГГХХ.dump
# Використання: ./scripts/backup.sh   (запускати з кореня проєкту)
# Відновлення: docker compose exec -T db pg_restore -U osa -d osa --clean < файл.dump
set -e
mkdir -p backups
docker compose exec -T db pg_dump -U osa -d osa -Fc > "backups/osa_$(date +%F_%H%M).dump"
echo "Готово: backups/osa_$(date +%F_%H%M).dump"
