// Text that may be cut: whole under the pointer, when it is.
import QtQuick
import QtQuick.Controls

Txt {
    id: told
    property string whole: text  // What it says, if ``text`` holds marks.
    HoverHandler { id: over }
    ToolTip.visible: over.hovered && told.truncated
    ToolTip.text: whole
    ToolTip.delay: 300
}
