// A switch between states, side by side (« Grille | En grand | Carte », « 1 | 2 | 4 »,
// « Fiche | Retouche »): one object in the theme (quick/pieces: theme.track), its words parted by
// thin lines, the one chosen apart on it (theme.choice).
// choices: [{key, label, tip}]; current: the lit key ("" for none); picked(key) on a click.
import QtQuick
import QtQuick.Controls

Item {
    id: seg
    property var choices: []
    property string current: ""
    property int itemWidth: 0  // 0: each as wide as its word.
    signal picked(string key)

    implicitWidth: row.width + 6
    implicitHeight: 36
    Loader { anchors.fill: parent; source: "pieces/" + theme.track + ".qml" }

    Row {
        id: row
        x: 3; y: 3
        spacing: 2
        Repeater {
            model: seg.choices
            AbstractButton {
                id: choice
                readonly property bool lit: modelData.key === seg.current
                readonly property bool allowed: modelData.enabled !== false  // Else greyed, its reason on hover.
                width: seg.itemWidth > 0 ? seg.itemWidth : word.implicitWidth + 24
                height: 30
                focusPolicy: Qt.NoFocus
                hoverEnabled: true
                ToolTip.visible: hovered && !!modelData.tip
                ToolTip.text: modelData.tip || ""
                ToolTip.delay: 600
                background: Item {
                    Rectangle {  // Under the mouse.
                        anchors.fill: parent
                        visible: !choice.lit && choice.hovered && choice.allowed
                        radius: 6 * theme.round
                        color: colours.choice_other
                        opacity: 0.1
                    }
                    Rectangle {  // Between two words, neither chosen.
                        visible: index > 0 && !choice.lit && seg.choices[index - 1].key !== seg.current
                        x: -1; y: 7; width: 1; height: parent.height - 14
                        color: colours.choice_other
                        opacity: 0.3
                    }
                    Loader {
                        anchors.fill: parent
                        active: choice.lit
                        source: "pieces/" + theme.choice + ".qml"
                    }
                }
                contentItem: Txt {
                    id: word
                    text: modelData.label
                    horizontalAlignment: Text.AlignHCenter
                    color: choice.lit ? colours.choice : colours.choice_other
                    opacity: choice.allowed ? 1 : 0.55
                    font.weight: choice.lit ? Font.DemiBold : Font.Normal
                }
                onClicked: if (allowed) seg.picked(modelData.key)
            }
        }
    }
}
