#!/bin/bash
# Phoenix AaaS — Automated Backup Script
# Backs up PostgreSQL data (knowledge base) and Model weights

BACKUP_DIR="/backups/$(date +%Y-%m-%d_%H-%M-%S)"
mkdir -p "$BACKUP_DIR"

echo "Starting backup to $BACKUP_DIR..."

# 1. Backup PostgreSQL
echo "Backing up Database..."
docker exec phoenix-postgres pg_dump -U phoenix phoenix_aas > "$BACKUP_DIR/db_dump.sql"

# 2. Backup Model Metadata / Fine-tuned weights (if any)
echo "Backing up fine-tuned models..."
# Assuming fine-tuned weights are in a specific subfolder
if [ -d "/models/finetuned" ]; then
    tar -czf "$BACKUP_DIR/finetuned_models.tar.gz" -C /models finetuned
fi

# 3. Compress entire backup
cd /backups
tar -czf "backup_$(date +%Y-%m-%d).tar.gz" "$(basename "$BACKUP_DIR")"
rm -rf "$BACKUP_DIR"

echo "Backup completed successfully!"
