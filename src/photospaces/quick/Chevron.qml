// « This opens », « this unfolds »: a small drawn angle, never a typed sign.
import QtQuick

Image {
    property string way: "down"  // down, right, left
    property color ink: colours.muted
    width: 12; height: 12
    sourceSize: Qt.size(12, 12)
    source: "image://icon/chevron_" + way + "/" + ink
}
