// A button with a word: plain, primary (blue), danger (the trash's brick) or quiet (no frame until
// the mouse is on it: what is at hand without being the point of the page).
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: b
    property bool primary: false
    property bool danger: false
    property bool quiet: false
    property bool small: false
    property bool bare: false  // Part of a larger one, which draws the edge.
    property string tip: ""
    property string glyph: ""  // An icon before the word (quick/icons.py), if any.
    property bool opens: false  // A menu: a chevron after the word.
    implicitHeight: small ? Math.max(30, word.implicitHeight + 10) : Math.max(34, word.implicitHeight + 14)
    implicitWidth: content.implicitWidth + (quiet ? 18 : small ? 20 : 28)
    hoverEnabled: true
    focusPolicy: Qt.TabFocus  // A click leaves the keyboard where it was (the grid).
    opacity: enabled ? 1 : 0.6
    ToolTip.visible: tip !== "" && hovered
    ToolTip.text: tip
    ToolTip.delay: 600

    background: Rectangle {
        radius: 8 * theme.round
        color: b.primary ? (b.down ? colours.accent_dark : colours.accent)
                         : (b.down ? colours.accent_light : (b.quiet || b.bare ? (b.hovered ? colours.hover : "transparent") : colours.panel))
        border.width: b.primary || b.quiet || b.bare ? 0 : 1
        border.color: b.danger ? colours.trash
                      : (b.hovered ? colours.accent : colours.border_strong)
        Behavior on border.color { ColorAnimation { duration: 120 } }
        Rectangle {  // A label: a thin line inside its edge.
            visible: theme.labelled && !b.quiet && !b.bare
            anchors.fill: parent; anchors.margins: 2
            color: "transparent"
            border.color: b.primary ? colours.gilt : colours.border_strong
            opacity: b.primary ? 0.8 : 0.5
        }
    }
    contentItem: Item {
        implicitWidth: content.implicitWidth
        implicitHeight: content.implicitHeight
        Row {
            id: content
            anchors.centerIn: parent
            spacing: 6
            Image {
                visible: b.glyph !== ""
                anchors.verticalCenter: parent.verticalCenter
                source: b.glyph !== "" ? "image://icon/" + b.glyph + "/" + word.color : ""
                sourceSize: Qt.size(18, 18)
                width: 18; height: 18
            }
            Txt {
                id: word
                visible: text !== ""
                anchors.verticalCenter: parent.verticalCenter
                text: b.text
                font.pixelSize: page.display.fontSize - (b.small ? 3 : 2)
                font.weight: b.primary || b.danger ? Font.DemiBold : Font.Medium
                color: b.primary ? "white" : (b.danger ? colours.trash_dark : (b.quiet ? colours.muted : colours.text))
            }
            Chevron { visible: b.opens; anchors.verticalCenter: parent.verticalCenter; ink: word.color }
        }
    }
}
