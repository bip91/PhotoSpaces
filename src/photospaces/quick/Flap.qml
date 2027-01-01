// What stands beside the page and folds away (the sheet, the tools). In the themes where it unfolds
// (theme.unfolds), a flap: put away, it is edge on, standing towards the person; coming down flat,
// its hinge slides to the left; the other way round to close. Meanwhile it is over the page, whose
// photos are laid out once: when it lies flat, or as it begins to rise.
import QtQuick

Item {
    id: flap
    property bool wanted: false
    property int span: 372
    property int margin: 10  // Around it: on the left, its hinge.
    property bool flat: false  // Lying there: the page makes room for it.
    property real angle: 90  // How much it stands.
    default property alias content: leaf.data
    readonly property int room: flat ? span + margin : 0
    visible: flat || angle < 90

    property bool ready: false
    Component.onCompleted: { flat = wanted; angle = wanted ? 0 : 90; ready = true }
    onWantedChanged: {
        if (!ready) return
        turn.stop()
        if (!theme.unfolds) { angle = wanted ? 0 : 90; flat = wanted; return }
        if (!wanted) flat = false
        turn.to = wanted ? 0 : 90
        turn.start()
    }
    NumberAnimation {
        id: turn
        target: flap; property: "angle"
        duration: 380; easing.type: flap.wanted ? Easing.OutCubic : Easing.InCubic
        onFinished: if (flap.wanted) flap.flat = true
    }

    Item {
        id: hinged
        x: flap.width - flap.margin - flap.span + flap.span * (1 - Math.cos(flap.angle * Math.PI / 180))
        width: flap.span; height: flap.height
        Rectangle {  // Its shadow on the page, while it stands.
            visible: flap.angle > 0
            x: -flap.margin - width; width: 46 * flap.angle / 90; height: parent.height
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 1; color: "#40000000" }
            }
        }
        Item {
            id: leaf
            anchors.fill: parent
            transform: Rotation {
                origin.x: 0; origin.y: leaf.height / 2
                axis { x: 0; y: 1; z: 0 }
                angle: -flap.angle  // Towards the person.
            }
        }
        Loader {
            x: -flap.margin; width: flap.margin + 2; height: parent.height; z: 2
            active: theme.hinge !== ""
            source: active ? "pieces/" + theme.hinge + ".qml" : ""
        }
    }
}
