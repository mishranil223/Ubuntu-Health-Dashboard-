import os
import time
import subprocess
from datetime import datetime

import psutil
import pandas as pd
import streamlit as st


st.set_page_config(page_title="Ubuntu Health Dashboard", layout="wide")

# ---------- Helpers ----------
def run_cmd(cmd: list[str], timeout: int = 3) -> str:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=timeout, text=True)
        return out.strip()
    except Exception as e:
        return f"Error: {e}"

def bytes_human(n: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    i = 0
    n = float(n)
    while n >= 1024 and i < len(units) - 1:
        n /= 1024.0
        i += 1
    return f"{n:.2f} {units[i]}"

def seconds_human(s: float) -> str:
    s = int(s)
    days, rem = divmod(s, 86400)
    hrs, rem = divmod(rem, 3600)
    mins, sec = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hrs}h {mins}m"
    return f"{hrs}h {mins}m {sec}s"

def get_temps():
    temps = {}
    try:
        t = psutil.sensors_temperatures(fahrenheit=False)
        for name, entries in t.items():
            temps[name] = [{"label": e.label or name, "current": e.current, "high": e.high, "critical": e.critical} for e in entries]
    except Exception:
        pass
    return temps

def get_mounts_df():
    rows = []
    for p in psutil.disk_partitions(all=False):
        # Skip weird/readonly pseudo filesystems safely
        if p.fstype in ("squashfs", "tmpfs", "devtmpfs"):
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
            rows.append({
                "Mount": p.mountpoint,
                "FS": p.fstype,
                "Used": bytes_human(u.used),
                "Total": bytes_human(u.total),
                "Used%": u.percent,
            })
        except Exception:
            continue
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(by="Used%", ascending=False)
    return df

def top_processes(limit=10):
    procs = []
    for p in psutil.process_iter(attrs=["pid", "name", "username"]):
        try:
            cpu = p.cpu_percent(interval=None)  # requires prior call; we'll handle by warming up once
            mem = p.memory_info().rss
            procs.append({
                "PID": p.info["pid"],
                "Name": p.info["name"],
                "User": p.info["username"],
                "CPU%": cpu,
                "RAM": bytes_human(mem),
                "RAM_bytes": mem
            })
        except Exception:
            continue
    df = pd.DataFrame(procs)
    if df.empty:
        return df, df
    top_cpu = df.sort_values(by="CPU%", ascending=False).head(limit).drop(columns=["RAM_bytes"])
    top_ram = df.sort_values(by="RAM_bytes", ascending=False).head(limit).drop(columns=["RAM_bytes"])
    return top_cpu, top_ram

def service_status(names: list[str]):
    rows = []
    for n in names:
        out = run_cmd(["systemctl", "is-active", n], timeout=2)
        rows.append({"Service": n, "Status": out})
    return pd.DataFrame(rows)

def read_log_tail(path: str, lines: int = 80) -> str:
    if not os.path.exists(path):
        return f"{path} not found."
    return run_cmd(["bash", "-lc", f"tail -n {lines} {path}"], timeout=2)


# ---------- UI ----------
st.title("🩺 Ubuntu Health & Monitoring Dashboard")
st.caption("Local system overview (CPU/RAM/Disk/Network/Temps/Processes/Services/Logs)")

with st.sidebar:
    st.header("Controls")
    refresh_sec = st.slider("Auto-refresh (seconds)", 1, 30, 3)
    show_logs = st.checkbox("Show log tail", value=False)
    st.divider()
    st.subheader("Services to check")
    default_services = ["ssh", "docker", "cron", "ufw", "nginx", "apache2", "fail2ban"]
    services = st.multiselect("systemd services", options=sorted(set(default_services)), default=["ssh", "cron"])
    st.divider()
    st.subheader("Network interface")
    nics = list(psutil.net_io_counters(pernic=True).keys())
    nic = st.selectbox("NIC", options=nics if nics else ["(none)"])

# Warm up CPU percent so top processes CPU% isn't all 0
psutil.cpu_percent(interval=0.2)
for p in psutil.process_iter():
    try:
        p.cpu_percent(interval=None)
    except Exception:
        pass

# Snapshot
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
boot = psutil.boot_time()
uptime = time.time() - boot

cpu_pct = psutil.cpu_percent(interval=0.3)
cpu_freq = psutil.cpu_freq()
load1, load5, load15 = os.getloadavg() if hasattr(os, "getloadavg") else (None, None, None)

vm = psutil.virtual_memory()
sw = psutil.swap_memory()

mounts_df = get_mounts_df()

# Network rate (delta)
net1 = psutil.net_io_counters(pernic=True).get(nic) if nic and nic != "(none)" else None
time.sleep(0.5)
net2 = psutil.net_io_counters(pernic=True).get(nic) if nic and nic != "(none)" else None

rx_rate = tx_rate = None
if net1 and net2:
    rx_rate = (net2.bytes_recv - net1.bytes_recv) / 0.5
    tx_rate = (net2.bytes_sent - net1.bytes_sent) / 0.5

temps = get_temps()
top_cpu, top_ram = top_processes(limit=10)

# Layout
c1, c2, c3, c4 = st.columns(4)
c1.metric("CPU Usage", f"{cpu_pct:.1f}%")
c2.metric("RAM Used", f"{vm.percent:.1f}%", f"{bytes_human(vm.used)} / {bytes_human(vm.total)}")
c3.metric("Swap Used", f"{sw.percent:.1f}%", f"{bytes_human(sw.used)} / {bytes_human(sw.total)}")
c4.metric("Uptime", seconds_human(uptime), now)

st.divider()

left, right = st.columns([1.2, 1])

with left:
    st.subheader("System")
    sys_cols = st.columns(3)
    sys_cols[0].write(f"**Hostname:** {run_cmd(['hostname'])}")
    sys_cols[1].write(f"**Kernel:** {run_cmd(['uname','-r'])}")
    sys_cols[2].write(f"**OS:** {run_cmd(['bash','-lc','lsb_release -ds || cat /etc/os-release | head -n 1'])}")

    if load1 is not None:
        st.write(f"**Load Avg:** 1m `{load1:.2f}` • 5m `{load5:.2f}` • 15m `{load15:.2f}`")

    if cpu_freq:
        st.write(f"**CPU Freq:** current `{cpu_freq.current:.0f} MHz` (min `{cpu_freq.min:.0f}`, max `{cpu_freq.max:.0f}`)")

    st.subheader("Disks")
    if mounts_df.empty:
        st.info("No disk partitions found.")
    else:
        st.dataframe(mounts_df, use_container_width=True, hide_index=True)

with right:
    st.subheader("Network")
    if rx_rate is None:
        st.info("Network interface not available.")
    else:
        st.metric(f"{nic} RX", f"{bytes_human(rx_rate)}/s")
        st.metric(f"{nic} TX", f"{bytes_human(tx_rate)}/s")

    st.subheader("Temperatures")
    if not temps:
        st.info("No temperature sensors found. (Try: sudo sensors-detect --auto)")
    else:
        for sensor, entries in temps.items():
            for e in entries:
                st.write(f"**{sensor} / {e['label']}**: `{e['current']}°C`")

st.divider()

p1, p2 = st.columns(2)
with p1:
    st.subheader("Top Processes (CPU)")
    if top_cpu.empty:
        st.info("No process info available.")
    else:
        st.dataframe(top_cpu, use_container_width=True, hide_index=True)

with p2:
    st.subheader("Top Processes (RAM)")
    if top_ram.empty:
        st.info("No process info available.")
    else:
        st.dataframe(top_ram, use_container_width=True, hide_index=True)

st.divider()

st.subheader("Service Status")
if services:
    st.dataframe(service_status(services), use_container_width=True, hide_index=True)
else:
    st.info("Select services in the sidebar to check status.")

if show_logs:
    st.divider()
    st.subheader("Log Tail")
    log_choice = st.selectbox("Choose log", options=["/var/log/syslog", "/var/log/auth.log", "/var/log/kern.log"])
    st.code(read_log_tail(log_choice, lines=120), language="text")

# Auto refresh
time.sleep(refresh_sec)
st.rerun()
