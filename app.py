from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder='.')
CORS(app)

# ─────────────────────────────────────────────
#  DATA MODEL (from original backend)
# ─────────────────────────────────────────────
class Process:
    def __init__(self, pid, arrival, burst):
        self.pid = pid
        self.arrival = arrival
        self.burst = burst
        self.remaining = burst
        self.completed = False

def calculate_energy(freq):
    return freq * freq  # simplified model — same as original

# ─────────────────────────────────────────────
#  SCHEDULER LOGIC (from original backend)
# ─────────────────────────────────────────────
def run_scheduler(processes):
    time = 0
    completed = 0
    n = len(processes)
    total_energy = 0
    timeline = []        # list of {"pid","freq","start","end"} blocks
    results = {}         # pid → {wt, tat, ct, freq, energy}

    for p in processes:
        results[p.pid] = {"pid": p.pid, "wt": 0, "tat": 0, "ct": 0,
                          "freq": "-", "energy": 0.0}

    MAX_TIME = sum(p.burst for p in processes) + 20

    while completed < n and time < MAX_TIME:
        # Find shortest remaining job among arrived (SJF)
        idx = -1
        min_burst = float('inf')
        for i, p in enumerate(processes):
            if p.arrival <= time and not p.completed:
                if p.remaining < min_burst:
                    min_burst = p.remaining
                    idx = i

        if idx == -1:
            # Idle — CPU sleep state
            timeline.append({"pid": "IDLE", "freq": "idle",
                              "start": time, "end": time + 1})
            total_energy += 0.1
            time += 1
            continue

        # DVFS logic — exact mirror of original Python
        if processes[idx].remaining > 5:
            freq = 2.0
        else:
            freq = 1.0

        freq_key = "high" if freq == 2.0 else "low"
        e = calculate_energy(freq)

        timeline.append({"pid": f"P{processes[idx].pid}",
                          "freq": freq_key,
                          "start": time, "end": time + 1})

        processes[idx].remaining -= 1
        total_energy += e
        results[processes[idx].pid]["energy"] += e
        results[processes[idx].pid]["freq"] = freq_key
        time += 1

        if processes[idx].remaining == 0:
            processes[idx].completed = True
            completed += 1
            results[processes[idx].pid]["ct"]  = time
            results[processes[idx].pid]["tat"] = time - processes[idx].arrival
            results[processes[idx].pid]["wt"]  = (results[processes[idx].pid]["tat"]
                                                    - processes[idx].burst)

    # Compress timeline (merge consecutive same-pid blocks)
    compressed = []
    for block in timeline:
        if compressed and compressed[-1]["pid"] == block["pid"] \
                      and compressed[-1]["freq"] == block["freq"]:
            compressed[-1]["end"] = block["end"]
        else:
            compressed.append(dict(block))

    return compressed, list(results.values()), round(total_energy, 4)


# ─────────────────────────────────────────────
#  API ROUTES
# ─────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/schedule', methods=['POST'])
def schedule():
    data = request.get_json()
    if not data or 'processes' not in data:
        return jsonify({"error": "Missing 'processes' list"}), 400

    raw = data['processes']
    if not raw:
        return jsonify({"error": "Process list is empty"}), 400

    try:
        processes = [Process(p['pid'], int(p['arrival']), int(p['burst']))
                     for p in raw]
    except (KeyError, ValueError) as e:
        return jsonify({"error": f"Invalid process data: {e}"}), 400

    gantt, results, total_energy = run_scheduler(processes)

    avg_wt  = round(sum(r['wt']  for r in results) / len(results), 2)
    avg_tat = round(sum(r['tat'] for r in results) / len(results), 2)

    return jsonify({
        "gantt":        gantt,
        "results":      results,
        "total_energy": total_energy,
        "avg_wt":       avg_wt,
        "avg_tat":      avg_tat
    })


if __name__ == '__main__':
    print("─────────────────────────────────────────")
    print("  Energy-Efficient CPU Scheduler API")
    print("  Running at: http://127.0.0.1:5000")
    print("─────────────────────────────────────────")
    app.run(debug=True, port=5000)
