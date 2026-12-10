import os
import webbrowser
from all_ratios import extract_ratios
from make_pretty_list import build_html

def main():
    print("1/2: Extracting champion scaling ratios...")
    extract_ratios()

    print("2/2: Building HTML leaderboard...")
    html_path = build_html()

    print("Opening leaderboard in browser...")
    webbrowser.open(f"file:///{html_path.replace(os.sep, '/')}")

if __name__ == "__main__":
    main()
