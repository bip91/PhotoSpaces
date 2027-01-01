// A menu built by Python (page.*Menu()): headings, greyed lines with their
// reason, indented lines, at its head what it acts on. A click runs
// page.menus.run(id), or shows the menu the line opens in place of this one.
// A menu may have a field at its head: what is typed shows what it finds in
// place of the lines (page.menus.find); arrows and Enter choose.
import QtQuick
import QtQuick.Controls

Popup {
    id: menu
    margins: 6  // Always whole in the window, near its bottom too.
    property var items: []
    property var shown: []  // They, or what is found.
    property bool above: false
    property int menuWidth: 360
    property bool alignRight: false  // Its right edge on the anchor's (a panel on the right).

    property var head: null  // What it acts on, always in sight.
    property var field: null  // Its line, if there is one to type in.
    property int picked: -1  // The line Enter runs.

    function show(list, anchor, upwards) {
        field = list.find(line => line.find) || null
        input.text = ""
        head = list.find(line => line.target) || null
        items = list.filter(line => !line.find && !line.target)
        shown = items
        picked = -1
        above = !!upwards
        parent = anchor
        x = alignRight ? anchor.width - implicitWidth : 0
        y = Qt.binding(() => above ? -implicitHeight - 6 : anchor.height + 6)  // Another menu in its place, another height.
        open()
        if (field) input.forceActiveFocus()
    }

    // As it opened, whatever is typed: the field does not move under the eyes.
    readonly property int tall: Math.min(Math.max(items.reduce((sum, line) => sum + heightOf(line), 0), field ? 230 : 0), 560)
    function heightOf(line) { return line.heading ? 32 : 38 }

    function look() {
        const typed = input.text.trim() !== ""
        shown = typed ? page.menus.find(field.id, input.text) : items
        picked = typed ? shown.findIndex(line => line.enabled) : -1
    }

    function step(by) {
        for (let i = picked + by; i >= 0 && i < shown.length; i += by)
            if (shown[i].enabled) { picked = i; list.positionViewAtIndex(i, ListView.Contain); return }
    }

    function choose(line) {
        if (line.more) show(page.menus.open(line.id), parent, above)
        else { const id = line.id; close(); page.menus.run(id) }
    }

    padding: 6
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    implicitWidth: menuWidth + 2 * padding
    implicitHeight: tall + list.anchors.topMargin + 2 * padding
    background: Raised { }

    contentItem: Item {
        Rectangle {
            id: target
            visible: !!menu.head
            width: parent.width
            height: 42
            radius: 6 * theme.round
            color: colours.background
            Txt {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                text: menu.head ? menu.head.text : ""
                font.pixelSize: page.display.fontSize - 1
                font.weight: Font.Bold
            }
        }
        TextField {
            id: input
            y: menu.head ? target.height + 6 : 0
            visible: !!menu.field
            width: parent.width
            height: 40
            leftPadding: 12
            font.family: theme.acts; font.pixelSize: page.display.fontSize - 1
            color: colours.text
            placeholderText: menu.field ? menu.field.text : ""
            placeholderTextColor: colours.muted
            selectByMouse: true
            background: Rectangle {
                radius: 8 * theme.round; color: colours.panel
                border.width: input.activeFocus ? 2 : 1
                border.color: input.activeFocus ? colours.accent : colours.border_strong
            }
            onTextEdited: menu.look()
            Keys.onDownPressed: menu.step(1)
            Keys.onUpPressed: menu.step(-1)
            onAccepted: if (menu.picked >= 0) menu.choose(menu.shown[menu.picked])
        }
        ListView {
            id: list
            anchors.fill: parent
            anchors.topMargin: (menu.head ? target.height + 6 : 0) + (menu.field ? input.height + 6 : 0)
            clip: true
            model: menu.shown
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                width: ListView.view.width
                height: menu.heightOf(modelData)
                radius: 6 * theme.round
                color: modelData.enabled && (area.containsMouse || index === menu.picked) ? colours.accent_light : "transparent"
                Image {  // Its icon, if it has one (the stars of a rating).
                    id: glyph
                    visible: !!modelData.icon
                    anchors.verticalCenter: parent.verticalCenter
                    x: modelData.indent ? 30 : 12
                    width: 20; height: 20
                    sourceSize: Qt.size(20, 20)
                    source: modelData.icon ? "image://icon/" + modelData.icon + "/"
                                             + (modelData.tint ? colours[modelData.tint] : colours.text) : ""
                }
                Txt {
                    anchors.fill: parent
                    anchors.leftMargin: (modelData.indent ? 30 : 12) + (modelData.icon ? 30 : 0)
                    anchors.rightMargin: further.visible ? 32 : 12
                    text: modelData.text
                    font.pixelSize: modelData.heading ? page.display.fontSize - 3 : page.display.fontSize - 1
                    font.weight: modelData.heading ? Font.DemiBold : Font.Normal
                    color: modelData.heading || !modelData.enabled ? colours.muted
                           : (area.containsMouse ? colours.accent_dark : colours.text)
                }
                Chevron {  // Opens another menu in place of this one.
                    id: further
                    visible: !!modelData.more && modelData.icon !== "chevron_left"
                    way: "right"
                    anchors.right: parent.right; anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: modelData.enabled
                    cursorShape: modelData.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: menu.choose(modelData)
                }
            }
        }
    }
}
