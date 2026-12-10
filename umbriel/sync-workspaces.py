#!/usr/bin/env python3
import json
import subprocess
import sys

OUTPUTS = ["DP-1", "HDMI-A-1"]

def parse_state(items):
    active = {}
    focused_out = None
    win_by_out_idx = {}
    for ws in items:
        out = ws.get("output")
        idx = ws.get("index")
        if out in OUTPUTS and idx is not None:
            if ws.get("active"):
                active[out] = idx
            if ws.get("focused"):
                focused_out = out
            fwin = ws.get("focused_window")
            if fwin:
                win_by_out_idx[(out, idx)] = fwin
    return active, focused_out, win_by_out_idx

def main():
    proc = subprocess.Popen(
        ["umbriel", "subscribe", "workspaces"],
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    last_active = None
    last_focused = None

    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            items = msg.get("data", msg) if isinstance(msg, dict) else msg
        except Exception as e:
            print(f"Parse error: {e}", file=sys.stderr, flush=True)
            continue

        current, focused_out, win_map = parse_state(items)
        if not current:
            continue

        if last_active is None:
            last_active = current
            last_focused = focused_out
            continue

        changed_out = None
        target_idx = None
        for out in OUTPUTS:
            if out in current and out in last_active and current[out] != last_active[out]:
                changed_out = out
                target_idx = current[out]
                break

        if changed_out is not None:
            target_focus = last_focused if last_focused in OUTPUTS else changed_out

            for out in OUTPUTS:
                if out != changed_out and current.get(out) != target_idx:
                    subprocess.run(
                        ["umbriel", "msg", "workspace-switch", "--index", str(target_idx), "--output", out],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    current[out] = target_idx

            # Return focus without warping the mouse cursor
            target_win = win_map.get((target_focus, target_idx))
            if target_win:
                subprocess.run(
                    ["umbriel", "msg", "window-focus", str(target_win)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                # Fallback when the target workspace on the original monitor has no windows
                subprocess.run(
                    ["umbriel", "msg", "output-focus-next"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

        last_active = current
        if focused_out in OUTPUTS:
            last_focused = focused_out

if __name__ == "__main__":
    main()

