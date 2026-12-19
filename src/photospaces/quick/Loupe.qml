import QtQuick
import QtQuick.Shapes

Shape {
    width: 18; height: 18
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
        strokeColor: colours.muted; strokeWidth: 2; fillColor: "transparent"
        PathAngleArc { centerX: 7.5; centerY: 7.5; radiusX: 6; radiusY: 6; sweepAngle: 360 }
    }
    ShapePath {
        strokeColor: colours.muted; strokeWidth: 2; capStyle: ShapePath.RoundCap
        startX: 12; startY: 12
        PathLine { x: 17; y: 17 }
    }
}
