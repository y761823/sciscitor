import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


Item {
    id: bubble

    required property int index
    required property string role
    required property string text

    // Thinking streamed before the answer; empty for models that do not think.
    required property string reasoning

    // Cost line of this answer: time, speed and tokens.
    required property string stats

    // True while this row is the one receiving chunks.
    property bool streaming: false

    // The panel opens by itself while the model thinks and folds away as soon
    // as the answer starts; from then on a click on the header moves it.
    property bool reasoningPinned: false
    property bool reasoningOpen: false

    // A recycled delegate is about to show another message: forget the choice
    // the reader made for the previous one.
    onIndexChanged: {
        bubble.reasoningPinned = false
        bubble.reasoningOpen = false
    }

    readonly property bool isError: bubble.role === "error"
    readonly property bool thinking: bubble.streaming && bubble.reasoning.length > 0
                                     && bubble.text.length === 0
    readonly property bool hasReasoning: bubble.role === "assistant"
                                         && bubble.reasoning.length > 0
    readonly property bool reasoningShown: bubble.reasoningPinned
                                           ? bubble.reasoningOpen : bubble.thinking

    implicitHeight: layout.implicitHeight
    implicitWidth: layout.implicitWidth
    width: ListView.view ? ListView.view.width : implicitWidth

    ColumnLayout {
        id: layout
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        spacing: 4

        Label {
            text: bubble.role === "user" ? qsTr("You")
                : bubble.role === "assistant" ? qsTr("Assistant") : qsTr("Error")
            font.bold: true
            color: bubble.isError ? "#b3261e" : palette.mid
        }

        // Header of the thinking panel, also the button that unfolds it.
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: reasoningHeader.implicitHeight
            visible: bubble.hasReasoning

            RowLayout {
                id: reasoningHeader
                anchors.left: parent.left
                anchors.right: parent.right
                spacing: 4

                Label {
                    text: bubble.reasoningShown ? "\u25be" : "\u25b8"
                    color: palette.mid
                    font.pixelSize: 12
                }

                Label {
                    text: bubble.thinking ? qsTr("Thinking\u2026") : qsTr("Reasoning")
                    color: palette.mid
                    font.pixelSize: 12
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    bubble.reasoningPinned = true
                    bubble.reasoningOpen = !bubble.reasoningShown
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: reasoningText.contentHeight + 16
            visible: bubble.hasReasoning && bubble.reasoningShown
            radius: 4
            color: palette.alternateBase

            TextEdit {
                id: reasoningText
                anchors.fill: parent
                anchors.margins: 8
                text: bubble.reasoning
                textFormat: TextEdit.MarkdownText
                wrapMode: TextEdit.Wrap
                readOnly: true
                selectByMouse: true
                color: palette.text
                font.pixelSize: 12
            }
        }

        TextEdit {
            Layout.fillWidth: true
            // A TextEdit sized exactly to its content height can lose the last
            // line entirely, so the text keeps a couple of pixels of slack.
            Layout.preferredHeight: contentHeight + 2

            // An empty reply is still on its way, so show something in place;
            // a reply that has not started because the model is thinking
            // already says so in the panel above.
            text: bubble.text.length > 0 ? bubble.text
                : (bubble.streaming && !bubble.thinking ? "\u2026" : "")
            textFormat: bubble.role === "user" ? TextEdit.PlainText : TextEdit.MarkdownText
            wrapMode: TextEdit.Wrap
            readOnly: true
            selectByMouse: true
            color: bubble.isError ? "#b3261e" : "black"
        }

        Label {
            Layout.fillWidth: true
            visible: bubble.stats.length > 0
            text: bubble.stats
            color: palette.mid
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
    }
}
