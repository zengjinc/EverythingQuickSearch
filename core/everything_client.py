import os
import sys
import fnmatch
import datetime
import subprocess
import concurrent.futures
from dataclasses import dataclass
from typing import List, Optional, Tuple
import ctypes
from ctypes import wintypes

from core.logger import get_logger

logger = get_logger()


@dataclass
class EverythingResult:
    filename: str
    path: str
    full_path: str
    size: int  # in bytes
    modified_time: Optional[datetime.datetime]
    is_folder: bool = False

    @property
    def formatted_size(self) -> str:
        if self.is_folder:
            return ""
        if self.size < 1024:
            return f"{self.size} B"
        elif self.size < 1024 * 1024:
            return f"{self.size / 1024:.1f} KB"
        elif self.size < 1024 * 1024 * 1024:
            return f"{self.size / (1024 * 1024):.1f} MB"
        else:
            return f"{self.size / (1024 * 1024 * 1024):.2f} GB"

    @property
    def formatted_modified(self) -> str:
        if self.modified_time:
            return self.modified_time.strftime("%Y-%m-%d %H:%M:%S")
        return ""


# Everything SDK constants
EVERYTHING_OK = 0
EVERYTHING_ERROR_IPC = 2

EVERYTHING_REQUEST_FILE_NAME = 0x00000001
EVERYTHING_REQUEST_PATH = 0x00000002
EVERYTHING_REQUEST_FULL_PATH_AND_FILE_NAME = 0x00000004
EVERYTHING_REQUEST_EXTENSION = 0x00000008
EVERYTHING_REQUEST_SIZE = 0x00000010
EVERYTHING_REQUEST_DATE_MODIFIED = 0x00000040

EVERYTHING_SORT_NAME_ASCENDING = 1
EVERYTHING_SORT_NAME_DESCENDING = 2
EVERYTHING_SORT_SIZE_ASCENDING = 5
EVERYTHING_SORT_SIZE_DESCENDING = 6
EVERYTHING_SORT_DATE_MODIFIED_ASCENDING = 13
EVERYTHING_SORT_DATE_MODIFIED_DESCENDING = 14


def filetime_to_datetime(ft_low: int, ft_high: int) -> Optional[datetime.datetime]:
    """Converts a Windows FILETIME to a Python datetime object."""
    ft = (ft_high << 32) | ft_low
    if ft == 0:
        return None
    try:
        timestamp = (ft / 10000000) - 11644473600
        if timestamp < 0:
            return None
        return datetime.datetime.fromtimestamp(timestamp)
    except Exception:
        return None


def clean_extensions(ext_str: str) -> Tuple[List[str], str]:
    """
    Cleans up extension string.
    Input: '*.lua;*.py;*.bat' or 'png|jpg|tga' or '*.json, *.xml'
    Output: (['.lua', '.py', '.bat'], 'lua;py;bat')
    """
    if not ext_str or ext_str.strip() in ("*", "*.*"):
        return [], ""

    normalized = ext_str.replace("|", ";").replace(",", ";")
    ext_list = []
    clean_names = []

    for item in normalized.split(";"):
        item = item.strip()
        if not item or item in ("*", "*.*"):
            continue
        if item.startswith("*."):
            ext = item[1:].lower()
            name = item[2:].lower()
        elif item.startswith("."):
            ext = item.lower()
            name = item[1:].lower()
        elif item.startswith("*"):
            ext = item[1:].lower()
            name = item[1:].lower()
        else:
            ext = f".{item.lower()}"
            name = item.lower()

        if ext not in ext_list:
            ext_list.append(ext)
        if name and name not in clean_names:
            clean_names.append(name)

    return ext_list, ";".join(clean_names)


class EverythingClient:
    """
    Client interface to Voidtools Everything IPC service with high-performance
    fallback scanning and timeout safeguards.
    """

    def __init__(self):
        self._dll: Optional[ctypes.WinDLL] = None
        self._dll_available = False
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="EvIPC")
        self._init_dll()

    def _init_dll(self):
        """Attempts to load Everything64.dll or Everything32.dll."""
        is_64bit = sys.maxsize > 2**32
        dll_name = "Everything64.dll" if is_64bit else "Everything32.dll"

        base_dir = os.path.dirname(os.path.abspath(__file__))
        root_dir = os.path.dirname(base_dir)
        search_dirs = [
            base_dir,
            root_dir,
            os.getcwd(),
            r"C:\Program Files\Everything"
        ]

        dll_path = None
        for d in search_dirs:
            candidate = os.path.join(d, dll_name)
            if os.path.isfile(candidate):
                dll_path = candidate
                break

        if dll_path:
            try:
                self._dll = ctypes.WinDLL(dll_path)
                self._configure_dll_signatures()
                self._dll_available = True
                logger.info(f"Loaded {dll_name} from {dll_path}")
            except Exception as e:
                logger.error(f"Failed to load {dll_path}: {e}", exc_info=True)
                self._dll = None
                self._dll_available = False
        else:
            logger.warning(f"{dll_name} not found in search paths.")

    def _configure_dll_signatures(self):
        if not self._dll:
            return
        dll = self._dll

        dll.Everything_SetSearchW.argtypes = [ctypes.c_wchar_p]
        dll.Everything_SetSearchW.restype = None

        dll.Everything_SetRequestFlags.argtypes = [wintypes.DWORD]
        dll.Everything_SetRequestFlags.restype = None

        dll.Everything_SetMax.argtypes = [wintypes.DWORD]
        dll.Everything_SetMax.restype = None

        dll.Everything_SetSort.argtypes = [wintypes.DWORD]
        dll.Everything_SetSort.restype = None

        dll.Everything_QueryW.argtypes = [wintypes.BOOL]
        dll.Everything_QueryW.restype = wintypes.BOOL

        dll.Everything_GetNumResults.argtypes = []
        dll.Everything_GetNumResults.restype = wintypes.DWORD

        dll.Everything_GetLastError.argtypes = []
        dll.Everything_GetLastError.restype = wintypes.DWORD

        dll.Everything_IsDBLoaded.argtypes = []
        dll.Everything_IsDBLoaded.restype = wintypes.BOOL

        dll.Everything_GetResultFileNameW.argtypes = [wintypes.DWORD]
        dll.Everything_GetResultFileNameW.restype = ctypes.c_wchar_p

        dll.Everything_GetResultPathW.argtypes = [wintypes.DWORD]
        dll.Everything_GetResultPathW.restype = ctypes.c_wchar_p

        dll.Everything_GetResultFullPathNameW.argtypes = [wintypes.DWORD, ctypes.c_wchar_p, wintypes.DWORD]
        dll.Everything_GetResultFullPathNameW.restype = wintypes.DWORD

        dll.Everything_GetResultSize.argtypes = [wintypes.DWORD, ctypes.POINTER(ctypes.c_longlong)]
        dll.Everything_GetResultSize.restype = wintypes.BOOL

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        self._FILETIME = FILETIME
        dll.Everything_GetResultDateModified.argtypes = [wintypes.DWORD, ctypes.POINTER(FILETIME)]
        dll.Everything_GetResultDateModified.restype = wintypes.BOOL

        dll.Everything_IsFolderResult.argtypes = [wintypes.DWORD]
        dll.Everything_IsFolderResult.restype = wintypes.BOOL

    def is_everything_service_available(self) -> bool:
        """Checks if Everything IPC client is responding."""
        if not self._dll_available or not self._dll:
            return False
        try:
            return bool(self._dll.Everything_IsDBLoaded())
        except Exception:
            return False

    def ensure_everything_running(self):
        """Attempts to start Everything in background if not running."""
        try:
            ev_exe = r"C:\Program Files\Everything\Everything.exe"
            if os.path.exists(ev_exe):
                subprocess.Popen([ev_exe, "-startup"], shell=False)
                logger.info(f"Triggered background start: {ev_exe} -startup")
        except Exception as e:
            logger.warning(f"Could not start Everything.exe: {e}")

    def query(
        self,
        tag_path: str,
        extensions: str = "",
        keyword: str = "",
        max_results: int = 2000,
        sort_mode: str = "modified_desc"
    ) -> Tuple[List[EverythingResult], str]:
        """
        Executes search combining tag_path, extensions, and user keyword.
        Tries Everything IPC first with a strict 600ms timeout.
        Falls back to fast local folder scanner if IPC is unavailable or times out.
        Returns: (results_list, engine_name)
        """
        ext_list, clean_exts = clean_extensions(extensions)
        logger.debug(f"Query requested: path='{tag_path}', exts='{clean_exts}', kw='{keyword}', sort='{sort_mode}'")

        # 1. Try Everything IPC with timeout protection
        if self._dll_available and self._dll:
            try:
                future = self._executor.submit(
                    self._query_ipc, tag_path, clean_exts, keyword, max_results, sort_mode
                )
                # Wait maximum 0.6 seconds for IPC
                results = future.result(timeout=0.6)
                if results is not None:
                    logger.info(f"IPC search succeeded: {len(results)} items found")
                    return results, "Everything IPC"
            except concurrent.futures.TimeoutError:
                logger.warning("Everything IPC query timed out (exceeded 600ms). Falling back to local scanner.")
            except Exception as e:
                logger.warning(f"Everything IPC query exception: {e}. Falling back to local scanner.")

        # 2. Fallback to rapid local directory scanner
        logger.info(f"Using local directory scanner on: '{tag_path}'")
        results = self._query_local(tag_path, ext_list, keyword, max_results, sort_mode)
        logger.info(f"Local scanner finished: {len(results)} items found")
        return results, "本地快速扫描"

    def _query_ipc(
        self,
        tag_path: str,
        clean_exts: str,
        keyword: str,
        max_results: int,
        sort_mode: str
    ) -> Optional[List[EverythingResult]]:
        dll = self._dll
        if not dll:
            return None

        query_parts = []
        if tag_path:
            norm_path = os.path.normpath(tag_path)
            query_parts.append(f'"{norm_path}"')

        if clean_exts:
            query_parts.append(f"ext:{clean_exts}")

        if keyword:
            query_parts.append(keyword.strip())

        query_str = " ".join(query_parts).strip()
        dll.Everything_SetSearchW(query_str)
        dll.Everything_SetMax(max_results)

        flags = (
            EVERYTHING_REQUEST_FILE_NAME |
            EVERYTHING_REQUEST_PATH |
            EVERYTHING_REQUEST_SIZE |
            EVERYTHING_REQUEST_DATE_MODIFIED
        )
        dll.Everything_SetRequestFlags(flags)

        if sort_mode == "name_asc":
            dll.Everything_SetSort(EVERYTHING_SORT_NAME_ASCENDING)
        elif sort_mode == "name_desc":
            dll.Everything_SetSort(EVERYTHING_SORT_NAME_DESCENDING)
        elif sort_mode == "size_desc":
            dll.Everything_SetSort(EVERYTHING_SORT_SIZE_DESCENDING)
        elif sort_mode == "size_asc":
            dll.Everything_SetSort(EVERYTHING_SORT_SIZE_ASCENDING)
        elif sort_mode == "modified_asc":
            dll.Everything_SetSort(EVERYTHING_SORT_DATE_MODIFIED_ASCENDING)
        else:  # modified_desc
            dll.Everything_SetSort(EVERYTHING_SORT_DATE_MODIFIED_DESCENDING)

        success = dll.Everything_QueryW(True)
        if not success:
            err = dll.Everything_GetLastError()
            if err == EVERYTHING_ERROR_IPC:
                return None
            return []

        count = dll.Everything_GetNumResults()
        results: List[EverythingResult] = []

        buf = ctypes.create_unicode_buffer(512)
        size_val = ctypes.c_longlong(0)
        ft = self._FILETIME()

        for i in range(count):
            dll.Everything_GetResultFullPathNameW(i, buf, 512)
            full_path = buf.value

            fname = dll.Everything_GetResultFileNameW(i) or os.path.basename(full_path)
            fpath = dll.Everything_GetResultPathW(i) or os.path.dirname(full_path)

            size_bytes = 0
            if dll.Everything_GetResultSize(i, ctypes.byref(size_val)):
                size_bytes = max(0, size_val.value)

            dt_modified = None
            if dll.Everything_GetResultDateModified(i, ctypes.byref(ft)):
                dt_modified = filetime_to_datetime(ft.dwLowDateTime, ft.dwHighDateTime)

            is_dir = bool(dll.Everything_IsFolderResult(i))

            results.append(EverythingResult(
                filename=fname,
                path=fpath,
                full_path=full_path,
                size=size_bytes,
                modified_time=dt_modified,
                is_folder=is_dir
            ))

        return results

    def _query_local(
        self,
        tag_path: str,
        ext_list: List[str],
        keyword: str,
        max_results: int,
        sort_mode: str
    ) -> List[EverythingResult]:
        """
        Fast local recursive directory scan fallback with depth limit and safety checks.
        """
        if not tag_path or not os.path.exists(tag_path):
            logger.warning(f"Path does not exist: {tag_path}")
            return []

        results: List[EverythingResult] = []
        kw_lower = keyword.strip().lower() if keyword else ""
        norm_root = os.path.normpath(tag_path)

        stack = [norm_root]
        count = 0
        max_scan_time = 2.5  # Max 2.5 seconds scanning limit
        import time
        start_t = time.time()

        IGNORED_NAMES = {
            ".git", ".svn", ".vscode", "__pycache__", "node_modules",
            ".idea", "$recycle.bin", "system volume information"
        }

        try:
            while stack and count < max_results:
                if time.time() - start_t > max_scan_time:
                    logger.debug(f"Local scanner reached time limit of {max_scan_time}s, stopping scan.")
                    break

                current_dir = stack.pop()
                try:
                    with os.scandir(current_dir) as it:
                        for entry in it:
                            try:
                                name_lower = entry.name.lower()
                                if name_lower in IGNORED_NAMES:
                                    continue

                                is_dir = entry.is_dir(follow_symlinks=False)
                                if is_dir:
                                    stack.append(entry.path)
                                else:
                                    # Extension filtering
                                    if ext_list:
                                        if not any(name_lower.endswith(e) for e in ext_list):
                                            continue

                                    # Keyword filtering
                                    if kw_lower and kw_lower not in name_lower:
                                        continue

                                    stat = entry.stat(follow_symlinks=False)
                                    mtime = datetime.datetime.fromtimestamp(stat.st_mtime)

                                    results.append(EverythingResult(
                                        filename=entry.name,
                                        path=current_dir,
                                        full_path=entry.path,
                                        size=stat.st_size,
                                        modified_time=mtime,
                                        is_folder=False
                                    ))
                                    count += 1
                                    if count >= max_results:
                                        break
                            except (PermissionError, OSError):
                                continue
                except (PermissionError, OSError):
                    continue
        except Exception as e:
            logger.error(f"Local scan error: {e}", exc_info=True)

        # Sorting
        if sort_mode == "name_asc":
            results.sort(key=lambda r: r.filename.lower())
        elif sort_mode == "name_desc":
            results.sort(key=lambda r: r.filename.lower(), reverse=True)
        elif sort_mode == "size_desc":
            results.sort(key=lambda r: r.size, reverse=True)
        elif sort_mode == "size_asc":
            results.sort(key=lambda r: r.size)
        elif sort_mode == "modified_asc":
            results.sort(key=lambda r: r.modified_time or datetime.datetime.min)
        else:  # modified_desc
            results.sort(key=lambda r: r.modified_time or datetime.datetime.min, reverse=True)

        return results
