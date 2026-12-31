// A line of the column of views: a section title, a hint, or a view.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: line
    property var data_
    property var column: page.column  // Whose line it is (the settings have their own).
    readonly property bool isEntry: data_.kind === "entry"
    readonly property bool chosen: isEntry && data_.key === line.column.currentKey
    signal menu(string which, Item anchor)  // Its « … » (a place's own verbs): the column shows them.

    // Tighter than a button, still easy to hit (decided 2026-12-20): 32 px at 16, 41 at 22.
    readonly property int lineHeight: Math.round(page.display.fontSize * 1.6 + 6)
    implicitHeight: data_.kind === "section" ? lineHeight + 4 : (data_.kind === "hint" ? hint.implicitHeight + 10 : lineHeight)
    height: implicitHeight

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 1; anchors.bottomMargin: 1
        radius: 8
        visible: line.isEntry
        color: line.chosen ? colours.accent_light : (area.containsMouse ? "#F0EEE9" : "transparent")
        border.width: data_.emphasis ? 1 : 0
        border.color: "#9DB8F2"
    }
    MouseArea {
        id: area
        anchors.fill: parent
        enabled: line.isEntry
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: (mouse) => {
            if (mouse.button === Qt.RightButton) { if (data_.menu) line.menu(data_.line, dots) }
            else line.column.choose(data_.line)
        }
        // Its whole name when cut (a deep branch), with what it shows.
        readonly property bool cut: label.truncated
        ToolTip.visible: containsMouse && !dotsArea.containsMouse && (data_.tooltip !== "" || cut)
        ToolTip.text: cut && data_.tooltip.indexOf(data_.label) < 0
                      ? (data_.tooltip !== "" ? data_.label + "\n" + data_.tooltip : data_.label)
                      : data_.tooltip
        ToolTip.delay: cut ? 300 : 800
    }

    Txt {  // A hint where a section is empty.
        id: hint
        visible: data_.kind === "hint"
        anchors.left: parent.left; anchors.right: parent.right
        anchors.leftMargin: 10; anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        text: data_.label
        wrapMode: Text.WordWrap
        color: colours.muted
        font.pixelSize: page.display.fontSize - 3
        font.italic: true
    }

    RowLayout {
        visible: data_.kind !== "hint"
        anchors.fill: parent
        anchors.leftMargin: 8 + data_.depth * 16
        anchors.rightMargin: 10
        spacing: 6
        Item {  // Fold or unfold the subfolders.
            visible: data_.children || data_.depth > 0
            Layout.preferredWidth: 18
            Layout.fillHeight: true
            Txt {
                anchors.centerIn: parent
                visible: data_.children
                text: data_.open ? "▾" : "▸"
                color: colours.muted
            }
            MouseArea {
                anchors.fill: parent
                enabled: data_.children
                cursorShape: Qt.PointingHandCursor
                onClicked: line.column.toggleOpen(data_.line)
            }
        }
        Rectangle {
            visible: data_.emphasis
            Layout.preferredWidth: 10; Layout.preferredHeight: 10
            radius: 5
            color: colours.accent
        }
        Image {
            visible: data_.icon !== ""
            source: data_.icon !== "" ? "image://icon/" + data_.icon + "/"
                    + (data_.icon === "trash" ? colours.trash_dark : colours.accent_dark) : ""
            sourceSize: Qt.size(18, 18)
            Layout.preferredWidth: 18; Layout.preferredHeight: 18
        }
        Txt {
            id: label
            Layout.fillWidth: true
            Layout.alignment: data_.kind === "section" ? Qt.AlignBottom : Qt.AlignVCenter
            Layout.bottomMargin: data_.kind === "section" ? 6 : 0
            text: data_.label
            font.pixelSize: data_.kind === "section" ? 12 : page.display.fontSize - 1
            font.weight: data_.kind === "section" ? Font.Bold
                         : (line.chosen || data_.emphasis ? Font.DemiBold : Font.Normal)
            font.capitalization: data_.kind === "section" ? Font.AllUppercase : Font.MixedCase
            font.letterSpacing: data_.kind === "section" ? 0.8 : 0
            color: data_.kind === "section" ? colours.muted
                   : (line.chosen || data_.emphasis ? colours.accent_dark : colours.text)
        }
        Txt {  // « débranché »: a volume away, its photos still shown.
            visible: !!data_.note
            text: data_.note || ""
            font.pixelSize: page.display.fontSize - 3
            font.italic: true
            color: colours.muted
        }
        Rectangle {  // A section's « + »: « Ajouter un dossier… ».
            id: plus
            visible: data_.kind === "section" && !!data_.add
            Layout.alignment: Qt.AlignBottom
            Layout.bottomMargin: 2
            Layout.preferredWidth: 26; Layout.preferredHeight: 24
            radius: 6
            color: plusArea.containsMouse ? colours.border : "transparent"
            Txt { anchors.centerIn: parent; text: "+"; color: colours.accent
                  font.pixelSize: page.display.fontSize + 2; font.weight: Font.Bold }
            MouseArea {
                id: plusArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: line.column.sectionAdd(data_.add)
                ToolTip.visible: containsMouse && data_.tooltip !== ""
                ToolTip.text: data_.tooltip
                ToolTip.delay: 400
            }
        }
        Rectangle {  // « … »: its own verbs (also by a right click), shown on the line chosen or under the mouse.
            id: dots
            visible: data_.menu === true
            opacity: line.chosen || area.containsMouse || dotsArea.containsMouse ? 1 : 0
            Layout.preferredWidth: 24; Layout.preferredHeight: 22
            Layout.rightMargin: 2
            radius: 6
            color: dotsArea.containsMouse ? colours.border : "transparent"
            Image {
                anchors.centerIn: parent
                width: 14; height: 14
                source: "image://icon/dots/" + colours.muted
                sourceSize: Qt.size(14, 14)
            }
            MouseArea {
                id: dotsArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: line.menu(data_.line, dots)
                ToolTip.visible: containsMouse
                ToolTip.text: data_.menuTip
                ToolTip.delay: 600
            }
        }
        Txt {
            text: data_.count
            font.pixelSize: page.display.fontSize - 3
            color: colours.muted
        }
    }
}
