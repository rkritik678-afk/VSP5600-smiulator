import re

with open('ur_full_text.txt', 'r', encoding='utf-8') as f:
    text = f.read()

pages = text.split('=== PAGE ')

def get_page(num):
    for p in pages[1:]:
        p_num = int(p.split(' ===')[0])
        if p_num == num:
            return p.split(' ===\n', 1)[1] if ' ===\n' in p else p
    return ""

def get_page_range(start, end):
    res = []
    for num in range(start, end + 1):
        res.append(f"--- PAGE {num} ---\n" + get_page(num))
    return "\n".join(res)

# Let's write helper to extract specific sections
# 1. System requirements, limits, and specifications
with open('ur_spec_reqs.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(22, 60))

# 2. Pair states and state transitions
with open('ur_pair_states_text.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(13, 23))
    f.write(get_page_range(199, 215))

# 3. Journal architecture & options
with open('ur_journals_text.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(6, 12))
    f.write(get_page_range(50, 56))
    f.write(get_page_range(86, 92))
    f.write(get_page_range(158, 172))

# 4. Troubleshooting, SIMs, SSBs, and error codes
with open('ur_troubleshooting.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(288, 315))

# 5. CCI operations & CCI command mapping
with open('ur_cci_text.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(255, 288))

# 6. Remote paths & connectivity
with open('ur_remote_paths.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(74, 86))
    f.write(get_page_range(123, 142))

# 7. 3DC, GAD, TC configurations
with open('ur_3dc_gad_tc.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(23, 30))
    f.write(get_page_range(44, 49))
    f.write(get_page_range(101, 115))
    f.write(get_page_range(224, 255))

# 8. GUI dialogs / reference (lists parameters, options, defaults)
with open('ur_gui_reference.txt', 'w', encoding='utf-8') as f:
    f.write(get_page_range(316, 420))

print("Extracted core reference files successfully.")
