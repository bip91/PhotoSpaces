// A menu built by Python (page.*Menu()): headings, greyed lines with their
// reason, indented lines, at its head what it acts on. A click runs
// page.menus.run(id), or shows the menu the line opens in place of this one.
import QtQuick
import QtQuick.Controls

Popup {
    id: menu
    property var items: []
    property bool above: false
    property int menuWidth: 360
    property bool alignRight: false  // Its right edge on the anchor's (a panel on the right).

    function show(list, anchor, upwards) {
        items = list
        above = !!upwards
        parent = anchor
        x = alignRight ? anchor.width - implicitWidth : 0
        y = Qt.binding(() => above ? -implicitHeight - 6 : anchor.height + 6)  // Another menu in its place, another height.
        open()
    }

    padding: 6
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    implicitWidth: menuWidth + 2 * padding
    implicitHeight: Math.min(list.contentHeight, 560) + 2 * padding
    background: Rectangle { color: colours.panel; radius: 10; border.color: colours.border_strong }

    contentItem: ListView {
        id: list
        clip: true
        model: menu.items
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        delegate: Rectangle {
            width: ListView.view.width
            height: modelData.heading ? 32 : modelData.target ? 42 : 38
            radius: 6
            color: modelData.target ? colours.background : area.containsMouse && modelData.enabled ? colours.accent_light : "transparent"
            Image {  // Its icon, if it has one (the stars of a rating).
                id: glyph
                visible: !!modelData.icon
                anchors.verticalCenter: parent.verticalCenter
                x: modelData.indent ? 30 : 12
                width: 20; height: 20
                sourceSize: Qt.size(40, 40)
                source: modelData.icon ? "image://icon/" + modelData.icon + "/"
                                         + (modelData.tint ? colours[modelData.tint] : colours.text) : ""
            }
            Txt {
                anchors.fill: parent
                anchors.leftMargin: (modelData.indent ? 30 : 12) + (modelData.icon ? 30 : 0)
                anchors.rightMargin: 12
                text: modelData.text
                font.pixelSize: modelData.heading ? page.display.fontSize - 4 : page.display.fontSize - 1
                font.weight: modelData.heading || modelData.target ? Font.Bold : Font.Normal
                font.capitalization: modelData.heading ? Font.AllUppercase : Font.MixedCase
                color: modelData.target ? colours.text : modelData.heading || !modelData.enabled ? colours.muted
                       : (area.containsMouse ? colours.accent_dark : colours.text)
            }
            MouseArea {
                id: area
                anchors.fill: parent
                hoverEnabled: true
                enabled: modelData.enabled
                cursorShape: modelData.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: {
                    if (modelData.more) menu.show(page.menus.open(modelData.id), menu.parent, menu.above)
                    else { const id = modelData.id; menu.close(); page.menus.run(id) }
                }
            }
        }
    }
}
