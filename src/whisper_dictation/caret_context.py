"""Read-only focused-text context for conservative phrase capitalization."""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, replace
from pathlib import PureWindowsPath
from typing import Any, Callable

log = logging.getLogger(__name__)

_EDITOR_MARKERS = str.maketrans("", "", "\u200b\u200c\u200d\ufeff\ufffc")
_CARET_PREFIX_CHARS = 64
_SHEETS_CELL_EDITOR_ID = "waffle-rich-text-editor"
_UNAVAILABLE_CONTEXT_TARGET_ALLOWLIST = frozenset(
    {
        ("idea64.exe", "sunawtframe"),
        ("antigravity ide.exe", "chrome_widgetwin_1"),
        ("photoshop.exe", "photoshop"),
    }
)


@dataclass(frozen=True)
class FocusedControlDiagnostic:
    """Metadata-only snapshot of the focused UI Automation control."""

    foreground_executable: str = ""
    foreground_window_class: str = ""
    control_type: str = ""
    control_type_id: int | None = None
    class_name: str = ""
    automation_id: str = ""
    has_keyboard_focus: bool | None = None
    is_keyboard_focusable: bool | None = None
    is_enabled: bool | None = None
    is_offscreen: bool | None = None
    read_only: bool | None = None
    native_window_handle: int = 0
    top_level_hwnd: int = 0
    text_pattern: bool = False
    value_pattern: bool = False
    ancestor_classes: tuple[str, ...] = ()
    error: str = ""
    sheets_cell_editor_visible: bool = False

    @property
    def is_sheets_cell_editor(self) -> bool:
        return self.automation_id == _SHEETS_CELL_EDITOR_ID

    def as_dict(self) -> dict[str, Any]:
        """Return JSON-safe metadata without reading control content."""
        return {
            "foreground_executable": self.foreground_executable,
            "foreground_window_class": self.foreground_window_class,
            "control_type": self.control_type,
            "control_type_id": self.control_type_id,
            "class_name": self.class_name,
            "automation_id": self.automation_id,
            "has_keyboard_focus": self.has_keyboard_focus,
            "is_keyboard_focusable": self.is_keyboard_focusable,
            "is_enabled": self.is_enabled,
            "is_offscreen": self.is_offscreen,
            "read_only": self.read_only,
            "native_window_handle": self.native_window_handle,
            "top_level_hwnd": self.top_level_hwnd,
            "text_pattern": self.text_pattern,
            "value_pattern": self.value_pattern,
            "ancestor_classes": list(self.ancestor_classes),
            "error": self.error,
            "sheets_cell_editor_visible": self.sheets_cell_editor_visible,
        }


def _has_visible_text(text: str) -> bool:
    """Ignore whitespace and invisible markers exposed by rich text editors."""
    return bool(text.translate(_EDITOR_MARKERS).strip())


def _is_placeholder_context(
    document_text: str,
    line_text: str,
    selection_text: str,
    before_char: str,
    after_char: str,
) -> bool:
    """Recognize a rich editor exposing placeholder text as its document."""
    return (
        not selection_text
        and bool(document_text)
        and document_text[0] in ("\r", "\n")
        and not line_text.strip()
        and after_char in ("\r", "\n")
    )


def _trailing_line_break_count(text: str) -> int:
    """Count at most two logical CR/LF line breaks at the end of text."""
    count = 0
    cursor = len(text)
    while cursor > 0 and count < 2:
        if cursor >= 2 and text[cursor - 2 : cursor] == "\r\n":
            cursor -= 2
        elif text[cursor - 1] in ("\r", "\n"):
            cursor -= 1
        else:
            break
        count += 1
    return count


@dataclass(frozen=True)
class CaretContext:
    """Read-only text immediately surrounding the focused selection/caret."""

    available: bool = False
    injection_allowed: bool = False
    document_text: str = ""
    line_text: str = ""
    selection_text: str = ""
    before_char: str = ""
    after_char: str = ""
    preceding_line_breaks: int = 0
    target: FocusedControlDiagnostic | None = None
    preceding_text: str = ""

    @property
    def has_selection(self) -> bool:
        return bool(self.selection_text)

    @property
    def is_empty_document(self) -> bool:
        return (
            not _has_visible_text(self.document_text)
            or _is_placeholder_context(
                self.document_text,
                self.line_text,
                self.selection_text,
                self.before_char,
                self.after_char,
            )
        )

    @property
    def should_capitalize(self) -> bool:
        return (
            self.available
            and is_empty_casing_context(
                self.document_text,
                self.line_text,
                self.selection_text,
                self.before_char,
                self.after_char,
            )
        )


def classify_casing_context(
    context: CaretContext,
    manual_break_count: int = 0,
) -> str:
    """Classify boundaries using text anchored to the current caret."""
    if not context.injection_allowed or context.has_selection is True:
        return "none"
    if context.available:
        if context.is_empty_document:
            return "document"
        preceding_line_breaks = (
            context.preceding_line_breaks
            if isinstance(context.preceding_line_breaks, int)
            else 0
        )
        if preceding_line_breaks >= 2:
            return "paragraph"
        if preceding_line_breaks == 1:
            return "line"
        prefix = context.preceding_text or context.before_char
        lexical_dot = context.before_char == "." and context.after_char.isalnum()
        if (
            manual_break_count < 1
            and not lexical_dot
            and prefix.rstrip(" \t\"'\u2018\u2019\u201c\u201d\u00bb)]}").endswith((".", "?", "!"))
        ):
            return "sentence"
    if manual_break_count >= 2:
        return "paragraph"
    if manual_break_count == 1:
        return "line"
    return "none"


def is_empty_casing_context(
    document_text: str,
    line_text: str,
    selection_text: str,
    before_char: str = "",
    after_char: str = "",
) -> bool:
    """Return true only for an empty document or an empty unselected line."""
    if selection_text:
        return False
    if (
        not _has_visible_text(document_text)
        or _is_placeholder_context(
            document_text,
            line_text,
            selection_text,
            before_char,
            after_char,
        )
    ):
        return True
    return (
        not line_text.strip()
        and before_char in ("", "\r", "\n")
        and after_char in ("", "\r", "\n")
    )


def _foreground_target_binding() -> tuple[str, str, int]:
    """Return foreground executable, top-level window class, and top-level HWND on Windows."""
    if sys.platform != "win32":
        return "", "", 0

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    process_query_limited_information = 0x1000

    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    )
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetClassNameW.argtypes = (
        wintypes.HWND,
        wintypes.LPWSTR,
        ctypes.c_int,
    )
    user32.GetClassNameW.restype = ctypes.c_int
    kernel32.OpenProcess.argtypes = (
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
    )
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL

    window = user32.GetForegroundWindow()
    if not window:
        return "", "", 0
    process_id = wintypes.DWORD()
    if not user32.GetWindowThreadProcessId(window, ctypes.byref(process_id)):
        return "", "", 0
    window_class = ctypes.create_unicode_buffer(256)
    if not user32.GetClassNameW(
        window,
        window_class,
        len(window_class),
    ):
        return "", "", 0

    process = kernel32.OpenProcess(
        process_query_limited_information,
        False,
        process_id.value,
    )
    if not process:
        return "", "", 0
    try:
        capacity = wintypes.DWORD(32768)
        path = ctypes.create_unicode_buffer(capacity.value)
        if not kernel32.QueryFullProcessImageNameW(
            process,
            0,
            path,
            ctypes.byref(capacity),
        ):
            return "", "", 0
        return (
            PureWindowsPath(path.value).name.casefold(),
            window_class.value.casefold(),
            int(window),
        )
    finally:
        kernel32.CloseHandle(process)


def _foreground_target_identity() -> tuple[str, str]:
    """Return foreground executable and top-level window class on Windows."""
    binding = _foreground_target_binding()
    return binding[0], binding[1]


def foreground_target_binding() -> tuple[str, str, int] | None:
    """Return the foreground (executable, window class, HWND) without UI Automation."""
    executable, window_class, hwnd = _foreground_target_binding()
    if not executable or not window_class:
        return None
    return executable, window_class, hwnd


def foreground_target_identity() -> tuple[str, str] | None:
    """Return the foreground (executable, window class) without UI Automation."""
    executable, window_class = _foreground_target_identity()
    if not executable or not window_class:
        return None
    return executable, window_class


def _get_pattern(control: Any, pattern_id: int) -> Any | None:
    try:
        return control.GetPattern(pattern_id)
    except Exception:
        return None


def _control_type_name(auto: Any, control_type: int | None) -> str:
    if control_type is None:
        return ""
    return getattr(auto, "ControlTypeNames", {}).get(
        control_type,
        f"Unknown({control_type})",
    )


def _sheets_cell_editor_is_visible(control: Any, auto: Any) -> bool:
    """Sheets also focuses the cell editor while it is parked outside the grid."""
    try:
        bounds = control.BoundingRectangle
        if bounds.right <= bounds.left or bounds.bottom <= bounds.top:
            return False
        ancestor = control
        for _ in range(8):
            ancestor = ancestor.GetParentControl()
            if ancestor is None:
                break
            if ancestor.ControlType == auto.ControlType.DocumentControl:
                viewport = ancestor.BoundingRectangle
                return (
                    max(bounds.left, viewport.left) < min(bounds.right, viewport.right)
                    and max(bounds.top, viewport.top) < min(bounds.bottom, viewport.bottom)
                )
    except Exception:
        pass
    return False


def _focused_control_diagnostic(
    control: Any,
    auto: Any,
    executable_name: str,
    window_class: str,
    text_pattern: Any | None = None,
    value_pattern: Any | None = None,
    collect_ancestors: bool = True,
    top_level_hwnd: int = 0,
) -> FocusedControlDiagnostic:
    control_type = None
    try:
        control_type = int(control.ControlType)
    except Exception:
        pass

    read_only: bool | None = None
    if value_pattern is not None:
        try:
            read_only = bool(value_pattern.IsReadOnly)
        except Exception:
            pass
    if read_only is None and text_pattern is not None:
        try:
            selections = text_pattern.GetSelection()
            if len(selections) == 1:
                read_only = bool(
                    selections[0].GetAttributeValue(
                        auto.TextAttributeId.IsReadOnlyAttribute,
                    )
                )
        except Exception:
            pass

    def control_bool(name: str) -> bool | None:
        try:
            return bool(getattr(control, name))
        except Exception:
            return None

    def control_text(name: str) -> str:
        try:
            return str(getattr(control, name) or "")
        except Exception:
            return ""

    try:
        native_window_handle = int(control.NativeWindowHandle or 0)
    except Exception:
        native_window_handle = 0

    ancestor_classes: list[str] = []
    if collect_ancestors:
        try:
            ancestor = control.GetParentControl()
            while ancestor is not None and len(ancestor_classes) < 8:
                ancestor_classes.append(str(ancestor.ClassName or ""))
                ancestor = ancestor.GetParentControl()
        except Exception:
            pass

    automation_id = control_text("AutomationId")
    has_keyboard_focus = control_bool("HasKeyboardFocus")
    is_enabled = control_bool("IsEnabled")
    is_offscreen = control_bool("IsOffscreen")
    return FocusedControlDiagnostic(
        foreground_executable=executable_name,
        foreground_window_class=window_class,
        control_type=_control_type_name(auto, control_type),
        control_type_id=control_type,
        class_name=control_text("ClassName"),
        automation_id=automation_id,
        has_keyboard_focus=has_keyboard_focus,
        is_keyboard_focusable=control_bool("IsKeyboardFocusable"),
        is_enabled=is_enabled,
        is_offscreen=is_offscreen,
        read_only=read_only,
        native_window_handle=native_window_handle,
        top_level_hwnd=top_level_hwnd,
        text_pattern=text_pattern is not None,
        value_pattern=value_pattern is not None,
        ancestor_classes=tuple(ancestor_classes),
        sheets_cell_editor_visible=(
            automation_id == _SHEETS_CELL_EDITOR_ID
            and has_keyboard_focus is True
            and is_enabled is True
            and is_offscreen is False
            and _sheets_cell_editor_is_visible(control, auto)
        ),
    )


def get_focused_control_diagnostic(
    collect_ancestors: bool = True,
) -> FocusedControlDiagnostic:
    """Return focused-control metadata without reading text or changing state.

    Ancestry collection is needed only by the Photoshop layer-name
    discriminator; callers that never read ancestor classes pass
    ``collect_ancestors=False`` to skip the parent walk entirely."""
    executable_name, window_class, top_level_hwnd = _foreground_target_binding()
    try:
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            control = auto.GetFocusedControl()
            if control is None:
                return FocusedControlDiagnostic(
                    foreground_executable=executable_name,
                    foreground_window_class=window_class,
                    top_level_hwnd=top_level_hwnd,
                    error="no_focused_control",
                )
            text_pattern = _get_pattern(control, auto.PatternId.TextPattern)
            value_pattern = _get_pattern(control, auto.PatternId.ValuePattern)
            return _focused_control_diagnostic(
                control,
                auto,
                executable_name,
                window_class,
                text_pattern,
                value_pattern,
                collect_ancestors=collect_ancestors,
                top_level_hwnd=top_level_hwnd,
            )
    except Exception as exc:
        log.debug("Focused-control diagnostic failed", exc_info=True)
        return FocusedControlDiagnostic(
            foreground_executable=executable_name,
            foreground_window_class=window_class,
            top_level_hwnd=top_level_hwnd,
            error=type(exc).__name__,
        )


def is_docs_keyboard_proxy(target: FocusedControlDiagnostic) -> bool:
    """Docs routes keystrokes through a focused edit in an offscreen frame."""
    classes = target.ancestor_classes
    return (
        target.is_offscreen is True
        and target.has_keyboard_focus is True
        and target.is_enabled is True
        and target.control_type == "EditControl"
        and target.foreground_window_class.casefold() == "chrome_widgetwin_1"
        and target.foreground_executable.casefold() in {"brave.exe", "chrome.exe", "msedge.exe"}
        and target.text_pattern and target.value_pattern and target.read_only is False
        and any(
            "docs-texteventtarget-iframe" in frame.split() and "docs-gm" in body.split()
            for frame, body in zip(classes, classes[1:])
        )
    )


def _is_focused_writable_edit_control(control: Any, auto: Any, target: FocusedControlDiagnostic) -> bool:
    try:
        if not control.HasKeyboardFocus or not control.IsEnabled:
            return False
        if control.IsOffscreen:
            return is_docs_keyboard_proxy(target)
        if control.ControlType in (
            auto.ControlType.EditControl,
            auto.ControlType.DocumentControl,
        ):
            return True

        # Editable comboboxes (e.g. ARIA role="combobox" chat composers with
        # @-mention or /-command popups) expose TextPattern when writable.
        # Non-editable dropdowns lack TextPattern or fail the explicit
        # writable selection/read-only checks in get_caret_context().
        if control.ControlType == getattr(auto.ControlType, "ComboBoxControl", None):
            return _get_pattern(control, auto.PatternId.TextPattern) is not None

        # Some rich-text editors expose their editing surface as a group.
        # Recognize editor markers here; the caller still requires an
        # explicitly writable text selection before allowing any input.
        if control.ControlType != getattr(auto.ControlType, "GroupControl", None):
            return False
        class_names = str(control.ClassName or "").split()
        if {"tiptap", "ProseMirror"}.issubset(class_names):
            return _get_pattern(control, auto.PatternId.TextPattern) is not None
        if not {"editor_content", "notranslate"}.issubset(
            class_names
        ):
            return False
        parent = control.GetParentControl()
        if parent is None or not {"editor", "public_script_body"}.issubset(
            str(parent.ClassName or "").split()
        ):
            return False
        return _get_pattern(control, auto.PatternId.TextPattern) is not None
    except Exception:
        return False


def _utf16_index(value: str, offset: int) -> int:
    """Convert a Win32 UTF-16 selection offset to a Python string index."""
    encoded = value.encode("utf-16-le")
    byte_offset = max(0, min(len(encoded), int(offset) * 2))
    byte_offset -= byte_offset % 2
    return len(encoded[:byte_offset].decode("utf-16-le", errors="ignore"))


def _read_native_edit_context(
    handle: int,
    fallback_value: str,
) -> tuple[str, int, int] | None:
    """Read a native edit's value and selection using non-mutating Win32 calls."""
    if sys.platform != "win32" or not handle:
        return None

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = (
        wintypes.HWND,
        wintypes.LPWSTR,
        ctypes.c_int,
    )
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.SendMessageW.argtypes = (
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )
    # ctypes.wintypes does not expose LRESULT on this CPython build;
    # LRESULT is a pointer-sized signed integer on Win32/Win64.
    user32.SendMessageW.restype = ctypes.c_ssize_t

    length = max(0, int(user32.GetWindowTextLengthW(handle)))
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(handle, buffer, len(buffer))
    value = buffer.value or fallback_value

    selection = (wintypes.DWORD * 2)()
    user32.SendMessageW(
        handle,
        0x00B0,  # EM_GETSEL
        0,
        ctypes.addressof(selection),
    )
    start = _utf16_index(value, selection[0])
    end = _utf16_index(value, selection[1])
    if end < start:
        start, end = end, start
    return value, start, end


def _value_pattern_context(control: Any, value_pattern: Any) -> CaretContext:
    try:
        if value_pattern.IsReadOnly:
            return CaretContext()
        value = str(value_pattern.Value or "")
        handle = int(control.NativeWindowHandle or 0)
    except Exception:
        return CaretContext()

    native = _read_native_edit_context(handle, value)
    if native is None:
        # ValuePattern proves writable focus, but without a native selection
        # anchor we deliberately avoid fabricating caret or replacement state.
        return CaretContext(injection_allowed=True)

    value, start, end = native
    return CaretContext(
        available=True,
        injection_allowed=True,
        document_text=value,
        line_text=value,
        selection_text=value[start:end],
        before_char=value[start - 1 : start],
        after_char=value[end : end + 1],
        preceding_line_breaks=_trailing_line_break_count(value[:start]),
        preceding_text=value[max(0, start - _CARET_PREFIX_CHARS) : start],
    )


def is_allowlisted_unavailable_context_target(
    executable_name: str | None = None,
    window_class: str | None = None,
) -> bool:
    """Allow injection only into exact unsupported editor window identities."""
    if executable_name is None and window_class is None:
        executable_name, window_class = _foreground_target_identity()
    elif executable_name is None or window_class is None:
        return False
    return (
        PureWindowsPath(executable_name).name.casefold(),
        window_class.casefold(),
    ) in _UNAVAILABLE_CONTEXT_TARGET_ALLOWLIST


def get_caret_context() -> CaretContext:
    """Inspect focused UIA text without moving the caret or selection.

    Unsupported controls and probe failures return an unavailable context so the
    caller can retain its established conservative fallback."""
    executable_name, window_class, top_level_hwnd = _foreground_target_binding()
    try:
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            control = auto.GetFocusedControl()
            if control is None:
                return CaretContext(
                    injection_allowed=is_allowlisted_unavailable_context_target(
                        executable_name,
                        window_class,
                    ),
                    target=FocusedControlDiagnostic(
                        foreground_executable=executable_name,
                        foreground_window_class=window_class,
                        top_level_hwnd=top_level_hwnd,
                        error="no_focused_control",
                    ),
                )

            pattern = _get_pattern(control, auto.PatternId.TextPattern)
            value_pattern = _get_pattern(control, auto.PatternId.ValuePattern)
            target = _focused_control_diagnostic(
                control,
                auto,
                executable_name,
                window_class,
                pattern,
                value_pattern,
                top_level_hwnd=top_level_hwnd,
            )
            if target.is_sheets_cell_editor and not target.sheets_cell_editor_visible:
                return CaretContext(target=replace(target, error="sheets_cell_not_editing"))
            if not _is_focused_writable_edit_control(control, auto, target):
                return CaretContext(
                    injection_allowed=is_allowlisted_unavailable_context_target(
                        executable_name,
                        window_class,
                    ),
                    target=replace(target, error="ineligible_control"),
                )
            if pattern is None and value_pattern is not None:
                context = _value_pattern_context(control, value_pattern)
                return CaretContext(
                    available=context.available,
                    injection_allowed=context.injection_allowed,
                    document_text=context.document_text,
                    line_text=context.line_text,
                    selection_text=context.selection_text,
                    before_char=context.before_char,
                    after_char=context.after_char,
                    preceding_line_breaks=context.preceding_line_breaks,
                    preceding_text=context.preceding_text,
                    target=target,
                )
            if pattern is None:
                return CaretContext(
                    injection_allowed=is_allowlisted_unavailable_context_target(
                        executable_name,
                        window_class,
                    ),
                    target=replace(target, error="no_text_or_value_pattern"),
                )

            is_edit_control = control.ControlType == getattr(
                auto.ControlType, "EditControl", None
            )
            value_pattern_writable = False
            if value_pattern is not None:
                try:
                    vp_read_only = value_pattern.IsReadOnly
                    value_pattern_writable = (
                        isinstance(vp_read_only, (bool, int)) and not vp_read_only
                    )
                except Exception:
                    value_pattern_writable = False

            selections = pattern.GetSelection()
            if target.is_offscreen:
                # The hidden input buffers events. Its contents and caret do
                # not represent the visible document or its selection.
                if not value_pattern_writable or len(selections) > 1:
                    return CaretContext(target=replace(target, error="invalid_proxy"))
                if selections:
                    read_only = selections[0].GetAttributeValue(
                        auto.TextAttributeId.IsReadOnlyAttribute,
                    )
                    if isinstance(read_only, (bool, int)) and read_only:
                        return CaretContext(target=replace(target, error="proxy_read_only"))
                return CaretContext(injection_allowed=True, target=target)
            if len(selections) != 1:
                if is_edit_control and value_pattern_writable:
                    context = _value_pattern_context(control, value_pattern)
                    return CaretContext(
                        available=context.available,
                        injection_allowed=context.injection_allowed,
                        document_text=context.document_text,
                        line_text=context.line_text,
                        selection_text=context.selection_text,
                        before_char=context.before_char,
                        after_char=context.after_char,
                        preceding_line_breaks=context.preceding_line_breaks,
                        preceding_text=context.preceding_text,
                        target=target,
                    )
                return CaretContext(
                    target=replace(target, error=f"selection_count={len(selections)}")
                )
            selection = selections[0]
            selection_text = selection.GetText(-1)
            read_only = selection.GetAttributeValue(
                auto.TextAttributeId.IsReadOnlyAttribute,
            )
            if control.ControlType in (
                getattr(auto.ControlType, "GroupControl", None),
                getattr(auto.ControlType, "ComboBoxControl", None),
            ):
                if not isinstance(read_only, (bool, int)) or read_only != 0:
                    reason = (
                        f"strict_read_only={read_only}"
                        if isinstance(read_only, (bool, int))
                        else f"strict_read_only_sentinel:{type(read_only).__name__}"
                    )
                    return CaretContext(target=replace(target, error=reason))
                if (
                    control.ControlType
                    == getattr(auto.ControlType, "ComboBoxControl", None)
                    and value_pattern is not None
                    and not value_pattern_writable
                ):
                    return CaretContext(
                        target=replace(target, error="combobox_value_read_only")
                    )
            elif isinstance(read_only, (bool, int)):
                if bool(read_only):
                    return CaretContext(
                        target=replace(target, error=f"text_read_only={read_only}")
                    )
            elif not (is_edit_control and value_pattern_writable):
                return CaretContext(
                    target=replace(
                        target,
                        error=f"text_read_only_sentinel:{type(read_only).__name__}",
                    )
                )

            document_text = pattern.DocumentRange.GetText(-1)
            line = selection.Clone()
            line.ExpandToEnclosingUnit(auto.TextUnit.Line, waitTime=0)
            line_text = line.GetText(-1)

            before = selection.Clone()
            before.MoveEndpointByRange(
                auto.TextPatternRangeEndpoint.End,
                selection,
                auto.TextPatternRangeEndpoint.Start,
                waitTime=0,
            )
            before.MoveEndpointByUnit(
                auto.TextPatternRangeEndpoint.Start,
                auto.TextUnit.Character,
                -_CARET_PREFIX_CHARS,
                waitTime=0,
            )
            before_text = before.GetText(-1)

            after = selection.Clone()
            after.MoveEndpointByRange(
                auto.TextPatternRangeEndpoint.Start,
                selection,
                auto.TextPatternRangeEndpoint.End,
                waitTime=0,
            )
            after.MoveEndpointByUnit(
                auto.TextPatternRangeEndpoint.End,
                auto.TextUnit.Character,
                1,
                waitTime=0,
            )
            after_text = after.GetText(-1)

            return CaretContext(
                available=True,
                injection_allowed=True,
                document_text=document_text,
                line_text=line_text,
                selection_text=selection_text,
                before_char=before_text[-1:] if before_text else "",
                after_char=after_text[:1] if after_text else "",
                preceding_line_breaks=_trailing_line_break_count(before_text),
                preceding_text=before_text[-_CARET_PREFIX_CHARS:],
                target=target,
            )
    except Exception:
        injection_allowed = is_allowlisted_unavailable_context_target(
            executable_name,
            window_class,
        )
        log.debug("Focused text context unavailable", exc_info=True)
        return CaretContext(
            injection_allowed=injection_allowed,
            target=FocusedControlDiagnostic(
                foreground_executable=executable_name,
                foreground_window_class=window_class,
                top_level_hwnd=top_level_hwnd,
            ),
        )


@dataclass(frozen=True)
class TargetAcquisitionResult:
    """Diagnostic outcome of stable focus acquisition across window transitions."""

    context: CaretContext
    attempts: int
    stability_reason: str


def acquire_stable_caret_context(
    *,
    probe_fn: Callable[[], CaretContext] = get_caret_context,
    binding_fn: Callable[[], tuple[str, str, int]] = _foreground_target_binding,
    max_retries: int = 2,
    backoff_delays: tuple[float, ...] = (0.025, 0.050),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> TargetAcquisitionResult:
    """Acquire a stable focus context with bounded retry across window switches.

    Binds each probe to the foreground executable, top-level window class,
    and top-level HWND sampled around the UI Automation query. If the first
    probe is valid and stable, accepts immediately with zero retry delay.
    If denied or unstable, retries at most two times (capped at 75 ms total).
    """
    total_attempts = 1 + max_retries
    last_context = CaretContext()
    last_reason = "denied"
    completed_attempts = 0

    for attempt in range(1, total_attempts + 1):
        before_binding = binding_fn()
        try:
            context = probe_fn()
        except StopIteration:
            break
        completed_attempts = attempt
        after_binding = binding_fn()
        last_context = context

        window_changed = (
            before_binding != after_binding
            if (before_binding[2] > 0 or after_binding[2] > 0)
            else False
        )

        if window_changed:
            last_reason = "window_changed"
        elif not context.injection_allowed:
            last_reason = "denied"
        else:
            return TargetAcquisitionResult(
                context=context,
                attempts=attempt,
                stability_reason="stable",
            )

        if attempt < total_attempts:
            delay = backoff_delays[attempt - 1] if attempt - 1 < len(backoff_delays) else 0.0
            if delay > 0.0:
                sleep_fn(delay)

    return TargetAcquisitionResult(
        context=last_context,
        attempts=completed_attempts or total_attempts,
        stability_reason=last_reason,
    )


def should_capitalize_at_caret() -> bool:
    """Return conservative contextual capitalization for compatibility."""
    context = get_caret_context()
    return context.available and context.should_capitalize


def has_selected_text() -> bool:
    """Return true only when the focused UIA text control has selected text."""
    return get_caret_context().has_selection
