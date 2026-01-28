# 🩺 Ubuntu Health & Monitoring Dashboard

A lightweight **Ubuntu system health monitoring dashboard** built with **Python + Streamlit**.

It provides a real-time overview of:
- CPU usage, load average, and frequency
- Memory and swap usage
- Disk usage per mount point
- Network RX/TX rates
- System uptime and OS info
- Top processes by CPU and RAM
- Temperature sensors (if available)
- systemd service status
- Optional live system log tail

Perfect for:
- Linux learning labs
- Personal servers
- Data center / operations practice
- Demonstrating Linux monitoring skills

---

## 📊 Features

- Real-time system metrics
- Clean web UI (Streamlit)
- Auto-refresh with configurable interval
- Service health checks (systemd)
- Log monitoring (`syslog`, `auth.log`, `kern.log`)
- Runs locally or on LAN

---

## 🛠️ Tech Stack

- Python 3.10+
- Streamlit
- psutil
- pandas

---

## 🚀 Installation

```bash
git clone https://github.com/YOUR_USERNAME/ubuntu-health-dashboard.git
cd ubuntu-health-dashboard

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
