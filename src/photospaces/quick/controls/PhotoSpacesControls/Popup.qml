// What opens over the page comes in softly; what it is drawn on is Raised.qml.
import QtQuick
import QtQuick.Templates as T

T.Popup {
    implicitWidth: Math.max(implicitBackgroundWidth, contentWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight, contentHeight + topPadding + bottomPadding)
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120; easing.type: Easing.OutCubic } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 80 } }
    T.Overlay.modal: Rectangle { color: colours.veil }
    T.Overlay.modeless: Rectangle { color: "transparent" }
}
