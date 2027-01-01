// A button of the dark cards (the big view, the book): outlined, as in the
// mockup (docs/maquette/Zoom), filled when chosen.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: cb
    property color fill: "transparent"
    property color ink: colours.dark_text
    property color edgeColour: colours.dark_border
    property string glyph: ""
    property string tip: ""
    property int size: page.display.fontSize
    implicitHeight: 36
    implicitWidth: row.implicitWidth + 28
    hoverEnabled: true
    focusPolicy: Qt.NoFocus
    opacity: enabled ? 1 : 0.4
    ToolTip.visible: tip !== "" && hovered
    ToolTip.text: tip
    ToolTip.delay: 600
    background: Rectangle {
        radius: cb.implicitHeight > 40 ? 10 * theme.round : 8 * theme.round
        color: cb.hovered && cb.fill === Qt.color("transparent") ? "#2A2A27" : cb.fill
        border.width: cb.edgeColour === Qt.color("transparent") ? 0 : 1
        border.color: cb.edgeColour
    }
    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Image {
                visible: cb.glyph !== ""
                anchors.verticalCenter: parent.verticalCenter
                width: 20; height: 20
                sourceSize: Qt.size(20, 20)
                source: cb.glyph !== "" ? "image://icon/" + cb.glyph + "/" + cb.ink : ""
            }
            Txt {
                visible: cb.text !== ""
                anchors.verticalCenter: parent.verticalCenter
                text: cb.text
                color: cb.ink
                font.pixelSize: cb.size
                font.weight: Font.DemiBold
            }
        }
    }
}
