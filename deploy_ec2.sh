#!/bin/bash
set -e

echo "=========================================="
echo "DEPLOYING HITACHI VSP 5600 SIMULATOR"
echo "=========================================="

# 1. Setup 2GB Swap if not exists
if [ ! -f /swapfile ]; then
    echo "Creating 2GB swap file..."
    sudo fallocate -l 2G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=2048
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

# 2. Update apt and install prerequisites
echo "Updating apt packages..."
sudo apt update -y
sudo apt install -y python3 python3-pip python3-venv git nginx curl tar

# 3. Install Node.js 20 LTS if not installed
if ! command -v node &> /dev/null; then
    echo "Installing Node.js 20 LTS..."
    curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
    sudo apt install -y nodejs
fi

echo "Node version: $(node -v)"
echo "NPM version: $(npm -v)"
echo "Python version: $(python3 --version)"

# 4. Unpack project (accept update bundle, full bundle, or legacy bundle)
echo "Unpacking project..."
mkdir -p ~/VSP5600
BUNDLE=""
for candidate in ~/vsp5600_update_bundle.tar.gz ~/vsp5600_full_bundle.tar.gz ~/vsp5600_bundle.tar.gz; do
    if [ -f "$candidate" ]; then
        BUNDLE="$candidate"
        break
    fi
done
if [ -z "$BUNDLE" ]; then
    echo "ERROR: No vsp5600 bundle tarball found in ~/" >&2
    exit 1
fi
echo "Using bundle: $BUNDLE"
# Replace src/ and frontend/src/ cleanly so obsolete files from older deployments cannot break the build
rm -rf ~/VSP5600/src ~/VSP5600/frontend/src ~/VSP5600/frontend/dist
tar -xzf "$BUNDLE" -C ~/VSP5600

# 5. Setup Python Backend
echo "Setting up Python virtual environment..."
cd ~/VSP5600
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install --upgrade pip
pip install fastapi uvicorn requests pillow websockets starlette pytest
pip install -e .

# 6. Build Frontend production static bundle & grant Nginx read/traverse access
echo "Installing frontend dependencies and building production bundle..."
cd ~/VSP5600/frontend
npm ci || npm install
npm run build
chmod o+x /home/ubuntu
chmod o+x /home/ubuntu/VSP5600
chmod o+x /home/ubuntu/VSP5600/frontend
chmod -R a+rX /home/ubuntu/VSP5600/frontend/dist

# 7. Create Systemd Service for Backend (single worker for in-memory CanonicalStateTree, no auto-reload)
echo "Configuring Backend service..."
sudo tee /etc/systemd/system/vsp-backend.service > /dev/null <<EOF
[Unit]
Description=Hitachi VSP 5600 Simulator Backend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/VSP5600
ExecStart=/home/ubuntu/VSP5600/venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/home/ubuntu/VSP5600/src
# NOTE: Set VSP_REQUIRE_AUTH=true in /etc/vsp5600/vsp5600.env when using authenticated API clients
# or after adding a frontend login dialog (no login dialog is wired in the UI yet).
Environment=VSP_REQUIRE_AUTH=false
EnvironmentFile=-/etc/vsp5600/vsp5600.env

[Install]
WantedBy=multi-user.target
EOF

# Remove legacy dev-server frontend service if previously installed
if [ -f /etc/systemd/system/vsp-frontend.service ]; then
    sudo systemctl disable --now vsp-frontend || true
    sudo rm -f /etc/systemd/system/vsp-frontend.service
fi

# 8. Configure Nginx Reverse Proxy + Static Production Frontend
# IMPORTANT: Terminate TLS (HTTPS) in front of Nginx before any non-local exposure.
echo "Configuring Nginx..."
sudo tee /etc/nginx/sites-available/vsp5600 > /dev/null << 'EOF'
server {
    listen 80;
    server_name _;

    client_max_body_size 50M;

    root /home/ubuntu/VSP5600/frontend/dist;
    index index.html;

    # Backend APIs (includes full-path /ConfigurationManager/ Detailed REST API)
    location ~ ^/(api|v1|sim|ConfigurationManager)/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Backend WebSockets
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }

    # Static Frontend SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/vsp5600 /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t

# 9. Start and enable services
echo "Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable vsp-backend
sudo systemctl restart vsp-backend
sudo systemctl restart nginx

echo "=========================================="
echo "DEPLOYMENT COMPLETE!"
echo "NOTE: Configure /etc/vsp5600/vsp5600.env with custom passwords and VSP_CORS_ORIGINS,"
echo "and enable TLS/HTTPS before exposing beyond localhost/trusted lab VLAN."
echo "=========================================="
