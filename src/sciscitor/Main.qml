import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


ApplicationWindow {
    id: window
    width: 720
    height: 560
    minimumWidth: 360
    minimumHeight: 320
    visible: true
    title: "Sciscitor"

    function send() {
        if (backend.busy) {
            backend.stop()
            return
        }

        const text = promptField.text.trim()
        if (text.length === 0)
            return

        backend.request(text, modelField.text)
        promptField.clear()
        promptField.forceActiveFocus()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "Model"
            }

            TextField {
                id: modelField
                Layout.fillWidth: true
                text: backend.defaultModel
                placeholderText: "Model name"
            }

            Button {
                text: "New chat"
                enabled: transcript.count > 0
                onClicked: clearDialog.open()
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListView {
                id: transcript
                objectName: "transcript"
                anchors.fill: parent
                clip: true
                spacing: 16
                model: backend
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                // Keeps the newest text in sight, but stops following as soon
                // as the reader scrolls up to read something earlier.
                property bool following: true

                function atEnd() {
                    return contentY + height >= contentHeight - 4
                }

                onContentYChanged: following = atEnd()
                onContentHeightChanged: if (following) positionViewAtEnd()
                onCountChanged: {
                    following = true
                    positionViewAtEnd()
                }

                delegate: MessageBubble {
                    streaming: backend.streamingRow === index
                }
            }

            Label {
                anchors.centerIn: parent
                visible: transcript.count === 0
                text: "Ask a question to start."
                color: palette.mid
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextArea {
                id: promptField
                Layout.fillWidth: true
                Layout.preferredHeight: 84
                wrapMode: TextArea.Wrap
                placeholderText: "Ask a question"
                selectByMouse: true

                Keys.onPressed: (event) => {
                    if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter)
                        return
                    if (event.modifiers & Qt.ShiftModifier)
                        return
                    // An input method that is still picking a candidate keeps
                    // the Enter key; sending here would cut the word in half.
                    if (promptField.preeditText && promptField.preeditText.length > 0)
                        return
                    event.accepted = true
                    window.send()
                }
            }

            Button {
                Layout.alignment: Qt.AlignBottom
                text: backend.busy ? "Stop" : "Send"
                enabled: backend.busy || promptField.text.trim().length > 0
                onClicked: window.send()
            }
        }

        // Totals across the whole chat: time, tokens and context share.
        Label {
            Layout.fillWidth: true
            visible: backend.totals.length > 0
            text: backend.totals
            color: palette.mid
            font.pixelSize: 12
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
        }
    }

    Dialog {
        id: clearDialog
        anchors.centerIn: parent
        modal: true
        title: "New chat"
        standardButtons: Dialog.Ok | Dialog.Cancel

        Label {
            text: "Discard this conversation?"
        }

        onAccepted: {
            backend.newChat()
            promptField.clear()
            promptField.forceActiveFocus()
        }
    }
}