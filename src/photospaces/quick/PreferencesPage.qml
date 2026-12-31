// « Réglages », in the shape of the main page: categories on the left, a search above, cards.
// All it shows comes from Python (quick/preferences.py).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

FocusScope {
    id: prefs
    readonly property var p: page.preferences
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
                Btn { text: "‹ Retour aux photos"; onClicked: prefs.p.close() }
                Txt { text: "Réglages"; font.weight: Font.Bold; font.pixelSize: page.display.fontSize + 1 }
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
                            placeholderText: "Chercher un réglage : courriel, taille du texte, zip…"
                            placeholderTextColor: colours.muted
                            selectByMouse: true
                            background: null
                            onTextEdited: prefs.p.search(text)
                            Keys.onEscapePressed: (event) => {
                                if (text === "") prefs.p.close()
                                else { text = ""; prefs.p.search("") }
                            }
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Btn { text: "Annuler"; enabled: page.canUndo; tip: page.undoTip; onClicked: page.undo() }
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
                    model: prefs.p.lines
                    boundsBehavior: Flickable.StopAtBounds
                    delegate: ViewLine { width: ListView.view.width; data_: modelData; column: prefs.p }
                    Connections { target: prefs.p; function onChanged() { if (prefs.p.text === "") field.text = "" } }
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
                    Txt { text: prefs.p.title; font.weight: Font.Bold; font.pixelSize: page.display.fontSize + 4 }
                    Repeater {
                        model: prefs.p.cards
                        Column {
                            id: card
                            required property var modelData
                            width: cards.width
                            spacing: 6
                            Txt {
                                topPadding: 10
                                text: card.modelData.title
                                color: colours.muted
                                font.pixelSize: page.display.fontSize - 3; font.weight: Font.Bold
                                font.capitalization: Font.AllUppercase; font.letterSpacing: 0.8
                            }
                            Rectangle {
                                width: parent.width
                                height: rows.height
                                radius: 12
                                color: colours.panel
                                border.color: colours.border
                                Column {
                                    id: rows
                                    width: parent.width
                                    Repeater {
                                        model: card.modelData.rows
                                        PreferenceRow { width: rows.width; first: index === 0 }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
