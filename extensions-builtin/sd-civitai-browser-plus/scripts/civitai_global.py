from modules.shared import opts
do_debug_print = getattr(opts, "civitai_debug_prints", False)
def init():
    import warnings, os, json
    from urllib3.exceptions import InsecureRequestWarning
    warnings.simplefilter('ignore', InsecureRequestWarning)

    # keep our json out of webui's config_states folder: webui reads every json there as a saved
    # config state and logs an error for this one
    # built into reForge: user data goes to the data folder (next to config.json), not into the checkout
    from modules.paths_internal import data_path
    config_folder = os.path.join(data_path, "user", "civitai_browser")
    os.makedirs(config_folder, exist_ok=True)
    target = os.path.join(config_folder, "civitai_subfolders.json")
    for legacy in (os.path.join(os.getcwd(), "config_states", "civitai_subfolders.json"),
                   os.path.join(data_path, "extensions", "sd-civitai-browser-plus", "data", "civitai_subfolders.json")):
        if os.path.exists(legacy) and not os.path.exists(target):
            os.replace(legacy, target)
    
    global download_queue, last_version, cancel_status, recent_model, last_url, json_data, json_info, main_folder, previous_inputs, download_fail, sortNewest, isDownloading, old_download, scan_files, from_update_tab, url_list, print, subfolder_json
    
    cancel_status = None
    recent_model = None
    json_data = None
    json_info = None
    main_folder = None
    previous_inputs = None
    last_version = None
    url_list = {}
    download_queue = []

    subfolder_json = os.path.join(config_folder, "civitai_subfolders.json")
    if not os.path.exists(subfolder_json):
        with open(subfolder_json, 'w') as json_file:
            json.dump({}, json_file)
    
    from_update_tab = False
    scan_files = False
    download_fail = False
    sortNewest = False
    isDownloading = False
    old_download = False

_print = print
def print(print_message):
    _print(f'\033[96mCivitAI Browser+\033[0m: {print_message}')
    
def debug_print(print_message):
    if do_debug_print:
        _print(f'\033[96m[DEBUG] CivitAI Browser+\033[0m: {print_message}')