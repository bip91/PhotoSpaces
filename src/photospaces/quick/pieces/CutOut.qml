// The few one chooses among: a slip of paper in a window cut out of the cover.
import QtQuick

Rectangle {
    color: colours.panel
    border.color: colours.border_strong
    Rectangle {  // The thickness of the cover, above it.
        x: 1; y: 1; width: parent.width - 2; height: 5
        gradient: Gradient {
            GradientStop { position: 0; color: "#38000000" }
            GradientStop { position: 1; color: "#00000000" }
        }
    }
}
