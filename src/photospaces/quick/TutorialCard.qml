// « Premiers gestes » (quick/tutorial.py): what to do, and a frame around where. Only the card
// takes the clicks: the page is used as usual.
import QtQuick
import QtQuick.Layouts

Item {
    id: lesson
    readonly property var t: page.tutorial
    property var places: ({})  // The items of the page, by name.
    property real bottomEdge: height
    property real rightEdge: width
    visible: t.shown && !page.aside

    Rectangle {
        id: frame
        readonly property Item target: lesson.places[lesson.t.where] || null
        // Worked out again when the page is laid out again.
        readonly property rect at: { lesson.width; lesson.height; lesson.bottomEdge
            if (!target) return Qt.rect(0, 0, 0, 0)
            target.x; target.y; target.width; target.height
            const p = target.mapToItem(lesson, 0, 0)
            return Qt.rect(p.x, p.y, target.width, target.height) }
        visible: target !== null
        x: Math.max(2, at.x - 4); y: Math.max(2, at.y - 4)
        width: Math.min(at.width + 8, lesson.width - x - 2); height: Math.min(at.height + 8, lesson.height - y - 2)
        radius: 12
        color: "transparent"
        border.width: 3
        border.color: colours.accent
        SequentialAnimation on opacity {  // A few times, then still.
            running: frame.visible; loops: 3
            onStopped: frame.opacity = 1
            NumberAnimation { to: 0.25; duration: 450 }
            NumberAnimation { to: 1; duration: 450 }
        }
    }

    Rectangle {
        width: 352  // Beside the start page's buttons, at 1 366 px.
        height: content.implicitHeight + 32
        x: lesson.rightEdge - width - 24
        y: lesson.bottomEdge - height - 20
        radius: 12
        color: colours.panel
        border.width: 2
        border.color: colours.accent
        MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: (w) => w.accepted = true }
        ColumnLayout {
            id: content
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
            anchors.margins: 16
            spacing: 8
            Txt {
                visible: text !== ""
                text: lesson.t.step
                color: colours.muted
                font.pixelSize: page.display.fontSize - 3
            }
            Txt {
                Layout.fillWidth: true
                text: (lesson.t.done ? "✓  C'est fait" : lesson.t.title)
                color: lesson.t.done ? colours.accent_dark : colours.text
                font.pixelSize: page.display.fontSize + 2
                font.weight: Font.Bold
                wrapMode: Text.Wrap
            }
            Txt {
                Layout.fillWidth: true
                text: lesson.t.text
                opacity: lesson.t.done ? 0.4 : 1
                font.pixelSize: page.display.fontSize
                lineHeight: 1.2
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.topMargin: 4
                spacing: 10
                Btn { visible: lesson.t.ended; primary: true; text: "Fermer"; onClicked: lesson.t.close() }
                Btn { visible: lesson.t.ended; text: "Ouvrir l'aide"; onClicked: { lesson.t.close(); page.help.open() } }
                Btn { visible: !lesson.t.ended; text: "Passer"; tip: "Au geste suivant"; onClicked: lesson.t.forward() }
                Btn { visible: !lesson.t.ended; quiet: true; text: "Arrêter"
                      tip: "« Aide », « Premiers gestes » pour y revenir"; onClicked: lesson.t.close() }
            }
        }
    }
}
