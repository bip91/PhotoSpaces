// « Diaporama » (docs/05 A15, step V3): a window of its own, full screen,
// black. Python (quick/slideshow.py) says which photo or which chapter's
// card, and when to move on; this draws it, fades from one photo to the
// next, and shows its few commands while the mouse moves.
import QtQuick
import QtQuick.Controls
import QtQuick.Window

Window {
    id: show
    color: "black"
    title: "PhotoSpaces — diaporama"
    visible: false
    readonly property var s: page.slideshow

    Connections {
        target: page.slideshow
        function onShownChanged() {
            if (page.slideshow.shown) { show.showFullScreen(); show.requestActivate(); room.forceActiveFocus() }
            else show.close()
        }
    }
    onClosing: page.slideshow.close()  // The system closed it (Alt+F4): stop too.

    Item {
        id: room
        anchors.fill: parent
        focus: true
        Keys.onPressed: (event) => {
            if (event.key === Qt.Key_Escape) s.close()
            else if (event.key === Qt.Key_Space) s.toggle()
            else if (event.key === Qt.Key_Right) s.next()
            else if (event.key === Qt.Key_Left) s.previous()
            else return
            event.accepted = true
            controls.wake()
        }

        // Two pictures: the new one fades in over the old one.
        property bool frontIsA: true
        property string shown: s.image
        onShownChanged: {
            if (frontIsA) b.source = shown; else a.source = shown
            frontIsA = !frontIsA
        }
        component Picture: Image {
            property bool front: false
            anchors.fill: parent
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            sourceSize: Qt.size(Math.ceil(show.width * Screen.devicePixelRatio / 200) * 200,
                                Math.ceil(show.height * Screen.devicePixelRatio / 200) * 200)
            opacity: front && status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
        }
        Picture { id: a; front: room.frontIsA && room.shown !== "" }
        Picture { id: b; front: !room.frontIsA && room.shown !== "" }
        Image {  // The next photo, read before its turn (same address, same size: cached).
            visible: false
            asynchronous: true
            source: s.ahead
            sourceSize: a.sourceSize
        }

        // The page's words (its caption in the album), over the photo's foot:
        // the text frame of the template « captioned » (presentation/viewers).
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            // Over the photo's foot; above the commands while they show.
            y: Math.min(parent.height * 0.86, controls.visible ? controls.y - height - 16 : parent.height)
            Behavior on y { NumberAnimation { duration: 300 } }
            width: Math.min(parent.width * 0.8, said.implicitWidth + 40)
            height: said.implicitHeight + 20
            radius: 10
            color: "#A0000000"
            opacity: s.caption !== "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 500 } }
            Text {
                id: said
                anchors.centerIn: parent
                width: Math.min(implicitWidth, show.width * 0.8 - 40)
                text: s.caption
                color: "white"
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
                font.family: theme.acts; font.pixelSize: 28
            }
        }

        // A chapter's card: its title, how many photos.
        Column {
            anchors.centerIn: parent
            spacing: 14
            opacity: s.card !== "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 500 } }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: s.card
                color: "white"
                font.family: theme.acts; font.pixelSize: 54; font.weight: Font.Bold
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: s.cardDetail
                color: "#BDBAB2"
                font.family: theme.acts; font.pixelSize: 24
            }
        }
        Text {  // A file without a picture: its name.
            anchors.centerIn: parent
            visible: s.card === "" && s.image === "" && s.name !== ""
            text: s.name
            color: "#BDBAB2"
            font.family: theme.acts; font.pixelSize: 28
        }

        // The commands: they show while the mouse moves, and go.
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: controls.awake ? Qt.ArrowCursor : Qt.BlankCursor
            onPositionChanged: controls.wake()
            onClicked: controls.wake()
        }
        Rectangle {
            id: controls
            property bool awake: true
            function wake() { awake = true; sleep.restart() }
            Timer { id: sleep; interval: 2500; running: true; onTriggered: controls.awake = !s.playing && !s.ended ? true : false }
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: 40
            width: row.width + 32; height: 72
            radius: 14
            color: "#D0161615"
            opacity: awake || s.ended ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 300 } }
            Row {
                id: row
                anchors.centerIn: parent
                spacing: 10
                component Key: AbstractButton {
                    id: k
                    property bool chosen: false
                    property string tip: ""
                    height: 48
                    width: Math.max(56, label.implicitWidth + 28)
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    ToolTip.visible: tip !== "" && hovered
                    ToolTip.text: tip
                    ToolTip.delay: 600
                    background: Rectangle {
                        radius: 10
                        color: k.chosen ? "#F1EFEA" : (k.hovered ? "#3A3935" : "#2A2A27")
                    }
                    contentItem: Text {
                        id: label
                        text: k.text
                        color: k.chosen ? "#161615" : "#F1EFEA"
                        font.family: theme.acts; font.pixelSize: 18; font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: controls.wake()
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: s.ended ? "Fin du diaporama" : s.where
                    color: "#BDBAB2"
                    font.family: theme.acts; font.pixelSize: 16
                    rightPadding: 10
                }
                Key { text: "‹"; tip: "Précédente (←)"; onClicked: s.previous() }
                Key {
                    text: s.ended ? "Recommencer" : (s.playing ? "Pause" : "Reprendre")
                    tip: "Espace"
                    onClicked: s.toggle()
                }
                Key { text: "›"; tip: "Suivante (→)"; onClicked: s.next() }
                Repeater {
                    model: s.durations
                    Key {
                        text: modelData + " s"
                        chosen: modelData === s.seconds
                        tip: "Chaque photo reste " + modelData + " secondes"
                        onClicked: s.setSeconds(modelData)
                    }
                }
                Key {
                    text: s.kept !== "" ? s.kept : s.keepText
                    enabled: s.kept === ""
                    tip: "Garder ce diaporama : ses photos, leur durée, leurs chapitres"
                    onClicked: s.keep()
                }
                Key { text: "Fermer"; tip: "Revenir (Échap)"; onClicked: s.close() }
            }
        }
    }
}
