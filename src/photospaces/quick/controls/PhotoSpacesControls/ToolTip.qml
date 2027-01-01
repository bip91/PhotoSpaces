// A word of help under the mouse.
import QtQuick
import QtQuick.Templates as T

T.ToolTip {
    id: tip
    x: parent ? (parent.width - implicitWidth) / 2 : 0
    y: -implicitHeight - 6
    implicitWidth: Math.min(360, words.implicitWidth + leftPadding + rightPadding)
    implicitHeight: contentHeight + topPadding + bottomPadding
    margins: 6
    topPadding: 7; bottomPadding: 7; leftPadding: 11; rightPadding: 11
    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutsideParent | T.Popup.CloseOnReleaseOutsideParent
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 80 } }
    contentItem: Text {
        id: words
        text: tip.text
        font.family: theme.acts
        font.pixelSize: page.display.fontSize - 2
        color: colours.panel
        wrapMode: Text.Wrap
    }
    background: Rectangle { color: colours.raised_dark; radius: 6 * theme.round }
}
