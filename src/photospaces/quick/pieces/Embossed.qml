// The one chosen: a word embossed on plastic tape.
import QtQuick

Rectangle {
    radius: 2
    gradient: Gradient {
        GradientStop { position: 0; color: "#D23A31" }
        GradientStop { position: 0.15; color: "#B3201A" }
        GradientStop { position: 0.85; color: "#A51B16" }
        GradientStop { position: 1; color: "#7E120E" }
    }
}
