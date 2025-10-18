#!/usr/bin/env python3
"""
PingK — Live ping plotter & viewer
- Performs live ICMP ping tests and graphs latency in real time
- Saves results to CSV for later viewing
- Cooldown logic adds regular breaks between ping cycles
- Supports viewer mode for past logs (with file picker if no path given)
"""

# ==============================
# Imports & third-party config
# ==============================
import os, sys, time, csv, platform, subprocess, argparse
from datetime import datetime
import tkinter as tk
from tkinter import filedialog
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.animation as animation

# Hide Matplotlib toolbar and apply dark theme
matplotlib.rcParams["toolbar"] = "none"
plt.style.use("dark_background")

# ==============================
# Defaults & constants
# ==============================
SCROLLING = False                 # Enable scrolling x-axis window view
WINDOW_SIZE = 60                  # Visible x-axis window (seconds)
PING_INTERVAL = 1.0               # Seconds between pings
COOLDOWN_EVERY = 1800             # How often to take cooldown breaks (s)
COOLDOWN_DURATION = 30            # Duration of cooldown break (s)
LOG_DIR_DEFAULT = os.getcwd()     # Default directory for log files
TIMESTAMP_STR = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

# Color scheme (neon-on-dark aesthetic)
COLOR_SUCCESS = "#00FF66"
COLOR_TIMEOUT = "#FF3333"
COLOR_COOLDOWN = "#AAAAAA"

# ==============================
# Helper — single ping execution
# ==============================
def platform_ping(host: str) -> float | None:
    """Send a single ping using platform-appropriate command and parse latency."""
    system = platform.system().lower()
    cmd = ["ping", "-n", "1", "-w", "1000", host] if system == "windows" else ["ping", "-c", "1", "-W", "1", host]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True)
        for line in out.stdout.splitlines():
            if "time=" in line:
                tail = line.split("time=")[-1].split()[0]
                return float(tail.replace("ms", "").strip())
        return None
    except subprocess.CalledProcessError:
        return None

# ==============================
# Live mode — continuous ping + real-time plotting
# ==============================
def run_live_mode(target: str, *, log_dir: str, cooldown_every: int, cooldown_duration: int):
    """Continuously ping target, update Matplotlib chart live, and log CSV data."""
    log_file = os.path.join(log_dir, f"pingk_log-{TIMESTAMP_STR}.csv")
    print(f"Logging to: {log_file}")
    os.makedirs(log_dir, exist_ok=True)

    # Prepare CSV log file with header
    with open(log_file, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["timestamp", "latency_ms"])

        # Initialize data containers and state
        x_data, y_data = [], []
        start_ts = time.time()
        last_update_ts = start_ts
        success_count = timeout_count = 0
        cooldown_elapsed = cooldown_remaining = 0.0
        next_cooldown_at = start_ts + cooldown_every

        # --- Figure setup ---
        fig, ax = plt.subplots()
        try:
            fig.canvas.manager.set_window_title("PingK - Live")
        except Exception:
            pass
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Latency (ms)")
        ax.grid(True, alpha=0.3)

        # --- Legend setup (top-left overlay) ---
        legend_handles = [
            plt.Line2D([0], [0], color=COLOR_SUCCESS, lw=2, label="Success: 0"),
            plt.Line2D([0], [0], color=COLOR_TIMEOUT, lw=2, label="Timeouts: 0"),
            plt.Line2D([0], [0], color=COLOR_COOLDOWN, lw=2, label="Cooldown: 0s"),
            plt.Line2D([0], [0], color="none", lw=0, label="Run Time: 00:00:00"),
        ]
        legend = ax.legend(handles=legend_handles, loc="upper left", framealpha=0.75,
                           facecolor="#000000", edgecolor="none", fontsize=9)

        # Track cooldown spans for shaded background areas
        cooldown_spans, current_span_start = [], None

        # --- Animation update callback (called each frame) ---
        def update(_frame):
            """Perform one ping, update stats/plot, and handle cooldown logic."""
            nonlocal last_update_ts, success_count, timeout_count
            nonlocal cooldown_elapsed, cooldown_remaining, next_cooldown_at, current_span_start

            now = time.time()
            dt = now - last_update_ts
            last_update_ts = now
            elapsed = now - start_ts

            # Handle scheduled cooldown period
            if cooldown_remaining <= 0 and now >= next_cooldown_at:
                cooldown_remaining = float(cooldown_duration)
                next_cooldown_at += cooldown_every
                current_span_start = elapsed

            # During cooldown — skip pinging, mark as "cooldown"
            if cooldown_remaining > 0:
                chunk = min(dt, cooldown_remaining)
                cooldown_elapsed += chunk
                cooldown_remaining -= chunk
                writer.writerow([datetime.now().isoformat(), "cooldown"])
                csvfile.flush()
                latency = None
            else:
                # Normal ping operation
                if current_span_start is not None:
                    cooldown_spans.append((current_span_start, elapsed))
                    current_span_start = None
                latency = platform_ping(target)
                x_data.append(elapsed)
                y_data.append(latency if latency is not None else 0.0)
                writer.writerow([datetime.now().isoformat(), latency if latency is not None else "timeout"])
                csvfile.flush()
                timeout_count += 1 if latency is None else 0
                success_count += 1 if latency is not None else 0

            # --- Compute overall connection quality ---
            total = success_count + timeout_count
            quality = 100.0 if total == 0 else (success_count / total) * 100.0
            if quality == 100.0:
                q_color, q_label = ("#00B050", f"Ping quality: {quality:.1f}% (Good)")
            elif quality >= 95.0:
                q_color, q_label = ("#FFA500", f"Ping quality: {quality:.1f}% (Problems)")
            else:
                q_color, q_label = ("#CC3333", f"Ping quality: {quality:.1f}% (Poor)")

            # --- Build runtime clock ---
            hrs, rem = divmod(int(elapsed), 3600)
            mins, secs = divmod(rem, 60)
            runtime_str = f"{hrs:02}:{mins:02}:{secs:02}"

            # --- Redraw chart contents ---
            ax.clear()
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("Latency (ms)")
            ax.grid(True, alpha=0.3)

            # Plot latency line
            if x_data:
                ax.plot(x_data, y_data, lw=1.2, color=COLOR_SUCCESS)
            # Scatter red timeout markers
            t_idx = [i for i, v in enumerate(y_data) if v == 0.0]
            if t_idx:
                ax.scatter([x_data[i] for i in t_idx], [0.0]*len(t_idx), s=16, color=COLOR_TIMEOUT, zorder=5)
            # Shade cooldown regions
            for xs, xe in cooldown_spans:
                ax.axvspan(xs, xe, color=COLOR_COOLDOWN, alpha=0.15)
            if current_span_start is not None:
                ax.axvspan(current_span_start, elapsed, color=COLOR_COOLDOWN, alpha=0.15)

            # Adjust view limits (scrolling/static)
            if SCROLLING:
                ax.set_xlim(max(0, elapsed - WINDOW_SIZE), elapsed)
            else:
                ax.set_xlim(0, max(10, elapsed)); ax.relim(); ax.autoscale_view()
            ax.set_ylim(0, max(100, max(y_data)*1.2 if y_data else 100))

            # Title and legend refresh
            ax.set_title(q_label, color=q_color, fontsize=11, fontweight="bold")
            updated = [
                f"Success: {success_count:,}",
                f"Timeouts: {timeout_count:,}",
                f"Cooldown: {int(round(cooldown_elapsed))}s",
                f"Run Time: {runtime_str}",
            ]
            for handle, new_label in zip(legend.legend_handles, updated):
                handle.set_label(new_label)
            ax.legend(handles=legend.legend_handles, loc="upper left",
                      framealpha=0.75, facecolor="#000000", edgecolor="none", fontsize=9)
            return []

        # --- Start animation loop ---
        ani = animation.FuncAnimation(fig, update, interval=int(PING_INTERVAL * 1000), cache_frame_data=False)
        globals()['_pingk_anim'] = ani  # Prevent garbage collection
        plt.show()

# ==============================
# Viewer mode — open and plot saved CSV
# ==============================
def run_viewer_mode(filename: str | None):
    """Load an existing CSV log and visualize its contents with color-coded statuses."""
    # If no filename given, prompt user with file picker
    if not filename:
        root = tk.Tk(); root.withdraw()
        filename = filedialog.askopenfilename(
            title="Select PingK CSV Log",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*")]
        )
        root.destroy()
        if not filename:
            print("No file selected. Exiting."); return

    if not os.path.exists(filename):
        print(f"File not found: {filename}"); sys.exit(1)

    # --- Parse CSV data ---
    timestamps, latencies, success, timeouts, cooldown_rows = [], [], 0, 0, 0
    cooldown_indices = []

    with open(filename, 'r', newline='') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            val = row.get('latency_ms', '').strip().lower()
            timestamps.append(row.get('timestamp', ''))
            if val == 'timeout':
                latencies.append(0.0); timeouts += 1
            elif val == 'cooldown':
                latencies.append(float('nan')); cooldown_rows += 1; cooldown_indices.append(i)
            elif val:
                latencies.append(float(val)); success += 1

    # --- Compute quality summary ---
    total = success + timeouts
    quality = 100.0 if total == 0 else (success / total) * 100.0
    if quality == 100.0:
        q_color, q_label = ("#00B050", f"Quality: {quality:.1f}% (Good)")
    elif quality >= 95.0:
        q_color, q_label = ("#FFA500", f"Quality: {quality:.1f}% (Problems)")
    else:
        q_color, q_label = ("#CC3333", f"Quality: {quality:.1f}% (Poor)")

    # --- Figure and axis setup ---
    fig = plt.figure("PingK - Viewer")
    try: fig.canvas.manager.set_window_title("PingK - Viewer")
    except Exception: pass
    ax = plt.gca()

    # --- Plot main line ---
    ax.plot(latencies, lw=1.2, color=COLOR_SUCCESS)

    # Overlay red timeout markers
    timeout_indices = [i for i, v in enumerate(latencies) if v == 0.0]
    if timeout_indices:
        ax.scatter(timeout_indices, [0.0]*len(timeout_indices), s=16, color=COLOR_TIMEOUT, zorder=5)

    # Overlay shaded cooldown regions
    for idx in cooldown_indices:
        ax.axvspan(max(0, idx-1), idx+1, color=COLOR_COOLDOWN, alpha=0.15)

    # --- Styling and legend ---
    ax.set_title(q_label, color=q_color, fontsize=11, fontweight='bold')
    ax.set_xlabel('Samples'); ax.set_ylabel('Latency (ms)'); ax.grid(True, alpha=0.3)

    leg_items = [
        plt.Line2D([0], [0], color=COLOR_SUCCESS, lw=2, label=f'Success: {success:,}'),
        plt.Line2D([0], [0], color=COLOR_TIMEOUT, lw=2, label=f'Timeouts: {timeouts:,}'),
        plt.Line2D([0], [0], color=COLOR_COOLDOWN, lw=2, label=f'Cooldown: {cooldown_rows:,}')
    ]
    ax.legend(handles=leg_items, loc='upper left', framealpha=0.75,
              facecolor='#000000', edgecolor='none', fontsize=9)
    plt.show()

# ==============================
# Main — argument parsing & routing
# ==============================
def main():
    """Parse CLI arguments and route to live or viewer mode accordingly."""
    global SCROLLING, WINDOW_SIZE
    p = argparse.ArgumentParser(description="PingK — Live and Viewer")
    p.add_argument("target", nargs="?", default="1.1.1.1", help="Target host to ping (default: 1.1.1.1)")
    p.add_argument("--view", nargs="?", const="", help="Open viewer (optional CSV path)")
    p.add_argument("--log-dir", default=LOG_DIR_DEFAULT, help="Directory to write logs")
    p.add_argument("--cooldown-every", type=int, default=COOLDOWN_EVERY, help="Seconds between cooldowns")
    p.add_argument("--cooldown-duration", type=int, default=COOLDOWN_DURATION, help="Seconds per cooldown break")
    p.add_argument("--scrolling", action="store_true", help="Enable scrolling x-axis window")
    p.add_argument("--window-size", type=int, default=WINDOW_SIZE, help="Window size (s) when scrolling")

    args = p.parse_args()
    SCROLLING, WINDOW_SIZE = bool(args.scrolling), int(args.window_size)

    # Decide mode: viewer or live
    if args.view is not None:
        run_viewer_mode(args.view if args.view != '' else None)
    else:
        run_live_mode(args.target, log_dir=args.log_dir,
                      cooldown_every=int(args.cooldown_every),
                      cooldown_duration=int(args.cooldown_duration))

# ==============================
# Entry point
# ==============================
if __name__ == '__main__':
    main()
