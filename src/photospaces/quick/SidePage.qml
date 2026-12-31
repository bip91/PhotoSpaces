// A page over the main one, in its shape: a column on the left, a search above, what it holds
// in the middle. What it says comes from Python (quick/sidepage.py).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

FocusScope {
    id: side
    required property var p
    required property string heading
    property string placeholder
    property bool undoes: true  // Something here can be undone.
    property alias view: view
    readonly property real contentWidth: cards.width
    default property alias content: cards.data
    visible: p.shown
    Keys.onEscapePressed: p.close()
    onVisibleChanged: field.text = ""

    Rectangle { anchors.fill: parent; color: colours.background }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: (w) => w.accepted = true }  // Nothing reaches the page below.

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            color: colours.panel
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20; anchors.rightMargin: 20
                spacing: 14
                Btn { text: "‹ Retour aux photos"; onClicked: side.p.close() }
                Txt { text: side.heading; font.weight: Font.Bold; font.pixelSize: page.display.fontSize + 1 }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.maximumWidth: 560
                    Layout.preferredHeight: 44
                    radius: 10
                    color: colours.panel
                    border.width: field.activeFocus ? 2 : 1
                    border.color: field.activeFocus ? colours.accent : colours.border_strong
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 6
                        Loupe { Layout.rightMargin: 4 }
                        TextField {
                            id: field
                            Layout.fillWidth: true
                            font.family: "Inter"; font.pixelSize: page.display.fontSize - 1
                            color: colours.text
                            placeholderText: side.placeholder
                            placeholderTextColor: colours.muted
                            selectByMouse: true
                            background: null
                            onTextEdited: side.p.search(text)
                            Keys.onEscapePressed: (event) => {
                                if (text === "") side.p.close()
                                else { text = ""; side.p.search("") }
                            }
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Btn { visible: side.undoes; text: "Annuler"; enabled: page.canUndo; tip: page.undoTip; onClicked: page.undo() }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            Rectangle {
                Layout.preferredWidth: 264
                Layout.fillHeight: true
                color: colours.sidebar
                Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: colours.border }
                ListView {
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true
                    model: side.p.lines
                    boundsBehavior: Flickable.StopAtBounds
                    delegate: ViewLine { width: ListView.view.width; data_: modelData; column: side.p }
                    Connections {
                        target: side.p
                        function onChanged() { if (side.p.text === "") field.text = "" }
                    }
                }
            }
            Flickable {
                id: view
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentHeight: cards.height + 40
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                Column {
                    id: cards
                    x: 28; y: 20
                    width: Math.min(view.width - 56, 980)
                    spacing: 8
                    Txt { text: side.p.title; font.weight: Font.Bold; font.pixelSize: page.display.fontSize + 4 }
                }
            }
        }
    }
}
