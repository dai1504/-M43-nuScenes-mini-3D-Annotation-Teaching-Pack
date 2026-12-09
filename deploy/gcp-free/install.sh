#!/usr/bin/env bash
set -euo pipefail

# Run as the normal SSH user from this repository on Ubuntu 24.04.
if [[ "$(id -u)" -eq 0 ]]; then
  echo "Run this script as your SSH user, not root." >&2
  exit 1
fi
if ! command -v apt-get >/dev/null; then
  echo "This installer requires Ubuntu/Debian with apt-get." >&2
  exit 1
fi

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
app_user="$(id -un)"
app_group="$(id -gn)"

# The 1 GB VM needs swap for dependency installation and short demo bursts.
if [[ ! -f /swapfile ]]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
fi
if ! swapon --show=NAME --noheadings | grep -qx /swapfile; then
  sudo swapon /swapfile
fi
if ! grep -Eq '^/swapfile[[:space:]]' /etc/fstab; then
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-venv python3-pip nginx

python3 -m venv "$project_dir/.venv"
"$project_dir/.venv/bin/python" -m pip install --no-cache-dir --upgrade pip
"$project_dir/.venv/bin/python" -m pip install --no-cache-dir -r "$project_dir/requirements.txt"
"$project_dir/.venv/bin/python" -m pip install --no-cache-dir --no-deps -e "$project_dir"

launcher_file="$(mktemp)"
printf '#!/usr/bin/env bash\nset -euo pipefail\nexec %q run %q --server.address=127.0.0.1 --server.port=8501 --server.maxUploadSize=32 --server.maxMessageSize=32\n' \
  "$project_dir/.venv/bin/streamlit" "$project_dir/streamlit_app.py" > "$launcher_file"
sudo install -m 0755 "$launcher_file" /usr/local/bin/m43-demo-start
rm "$launcher_file"

service_file="$(mktemp)"
cat > "$service_file" <<EOF
[Unit]
Description=M43 Streamlit demo (Google Cloud Free Tier)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$app_user
Group=$app_group
WorkingDirectory=$project_dir
Environment=M43_FREE_TIER=1
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/local/bin/m43-demo-start
Restart=on-failure
RestartSec=5
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF
sudo install -m 0644 "$service_file" /etc/systemd/system/m43-demo.service
rm "$service_file"

nginx_file="$(mktemp)"
cat > "$nginx_file" <<'EOF'
server {
    listen 80;
    server_name _;
    client_max_body_size 32m;

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 3600s;
        proxy_buffering off;
    }
}
EOF
sudo install -m 0644 "$nginx_file" /etc/nginx/sites-available/m43-demo
rm "$nginx_file"
sudo ln -sfn /etc/nginx/sites-available/m43-demo /etc/nginx/sites-enabled/m43-demo
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable --now m43-demo nginx
sudo systemctl restart m43-demo nginx

echo "Installed. Check: sudo systemctl status m43-demo --no-pager"
echo "Local health: curl -fsS http://127.0.0.1:8501/_stcore/health"
echo "Open port 80 in the Google Cloud VPC firewall, then visit the VM's public IP."
