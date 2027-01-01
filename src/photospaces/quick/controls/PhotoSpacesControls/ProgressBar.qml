import QtQuick
import QtQuick.Templates as T

T.ProgressBar {
    id: bar
    implicitWidth: 200
    implicitHeight: 6
    background: Rectangle { radius: 3; color: colours.track }
    contentItem: Item {
        clip: true
        Rectangle {
            id: done
            height: parent.height; radius: 3
            width: bar.indeterminate ? parent.width / 4 : bar.visualPosition * parent.width
            color: colours.accent
            NumberAnimation on x {
                running: bar.indeterminate && bar.visible
                loops: Animation.Infinite
                from: -done.width; to: bar.width; duration: 1400
                onRunningChanged: if (!running) done.x = 0
            }
        }
    }
}
