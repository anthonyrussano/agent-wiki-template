#!/bin/sh
set -eu
umask 077
backup_dir=${LEARNING_BACKUP_DIR:?Set the private backup destination}
install -d -m 0700 "$backup_dir"
# Container destination is a unique snapshot in durable storage; SQLite backup handles WAL.
stamp=$(date -u +%Y%m%dT%H%M%SZ)
container_snapshot="/data/snapshot-$stamp.db"
container=$(docker ps -q --filter label=com.docker.compose.project=agent-learning --filter label=com.docker.compose.service=learning | head -n 1)
if [ -z "$container" ] && [ -f /etc/agent-learning/compose.yml ]; then
  container=$(docker compose -p agent-learning -f /etc/agent-learning/compose.yml ps -q learning)
fi
test -n "$container"
docker exec "$container" python -m agent_learning --db /data/learning.db backup "$container_snapshot"
install -m 0600 "/var/lib/agent-learning/data/snapshot-$stamp.db" "$backup_dir/$stamp.db"
rm "/var/lib/agent-learning/data/snapshot-$stamp.db"
# Bounded retention belongs only to this service's own timestamped snapshots.
find "$backup_dir" -maxdepth 1 -type f -name '20??????T??????Z.db' -mtime +14 -delete
