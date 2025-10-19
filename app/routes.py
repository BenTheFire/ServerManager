from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, send_file
import subprocess, psutil, os, time, glob

main = Blueprint("main", __name__)

ADMIN_PASSWORD = "BobTheBuilder22"


@main.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["logged_in"] = True
            return redirect(url_for("main.dashboard"))
        return render_template("login.html", error="Wrong password")
    return render_template("login.html")


@main.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("main.login"))
    return render_template("dashboard.html")


@main.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@main.route("/api/stats")
def api_stats():
    if not session.get("logged_in"): return "", 403
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage("/").percent
    return jsonify(cpu=cpu, ram=ram, disk=disk)


@main.route("/api/ping")
def api_ping():
    if not session.get("logged_in"): return "", 403
    t1 = time.time()
    t2 = time.time()
    return jsonify(ms=round((t2 - t1) * 1000, 2))


@main.route("/api/logs")
def api_logs():
    if not session.get("logged_in"): return "", 403
    try:
        logs = subprocess.check_output(
            ["journalctl", "-u", "satisfactory.service", "-n", "50", "--no-pager"],
            text=True
        )
    except subprocess.CalledProcessError:
        logs = "Failed to fetch logs."
    return jsonify(logs=logs)


@main.route("/api/action/<string:cmd>", methods=["POST"])
def api_action(cmd):
    if not session.get("logged_in"): return "", 403
    actions = {
        "start": ["sudo", "systemctl", "start", "satisfactory.service"],
        "stop": ["sudo", "systemctl", "stop", "satisfactory.service"],
        "restart": ["sudo", "systemctl", "restart", "satisfactory.service"],
        "reboot": ["sudo", "reboot"],
    }
    if cmd not in actions:
        return jsonify(error="Invalid command"), 400
    try:
        subprocess.run(actions[cmd], check=True)
        return jsonify(status="ok", cmd=cmd)
    except subprocess.CalledProcessError as e:
        return jsonify(status="error", error=str(e)), 500


@main.route("/api/download_save")
def api_download_save():
    if not session.get("logged_in"): return "", 403
    save_dir = "/home/serveruser/.config/Epic/FactoryGame/Saved/SaveGames/server"
    files = sorted(glob.glob(os.path.join(save_dir, "*.sav")), key=os.path.getmtime, reverse=True)
    if not files:
        return jsonify(error="No save files found"), 404
    latest = files[0]
    return send_file(latest, as_attachment=True)


LOG_FILE = "/home/serveruser/satisfactory/serverfiles/FactoryGame/Saved/Logs/FactoryGame.log"

def parse_log():
    active_players = set()
    chat_lines = []
    if not os.path.exists(LOG_FILE):
        return [], []

    # Read last 500 lines (or less) for performance
    with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()[-500:]

    for line in lines:
        line = line.strip()
        if "has connected" in line:
            name = line.split("'")[1]
            active_players.add(name)
        elif "has disconnected" in line:
            name = line.split("'")[1]
            active_players.discard(name)
        elif "[Chat]" in line:
            chat_lines.append(line)

    return sorted(active_players), chat_lines


@main.route("/api/players")
def api_players():
    players, _ = parse_log()
    return jsonify(players=players, count=len(players))


@main.route("/api/chat")
def api_chat():
    _, chat = parse_log()
    return jsonify(chat=chat[-50:])  # last 50 messages


@main.route("/api/full_log")
def api_full_log():
    if not os.path.exists(LOG_FILE):
        return jsonify(log="Log file not found.")

    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
            # return last 500 lines for performance
            lines = f.readlines()[-500:]
        return jsonify(log="".join(lines))
    except Exception as e:
        return jsonify(log=f"Error reading log: {str(e)}")


@main.route("/api/ping_dummy")
def api_ping_dummy():
    if not session.get("logged_in"): return "", 403
    return "", 200
