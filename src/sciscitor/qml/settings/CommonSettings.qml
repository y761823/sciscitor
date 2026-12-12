import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The Common page of the settings window: the choices that belong to no kit.
// Choosing a language only records the choice here; the window applies it when
// its OK is pressed, so Cancel leaves the language as it was.
Item {
    id: page

    // The language code chosen in the list.
    property string selected: "system"

    // What the backend answered when the last choice was tried.
    property string error: ""

    // Fill the radios from the language the window is speaking now.
    function load() {
        page.error = ""
        page.selected = language.choice
        page.show()
    }

    // Write the choice back; false tells the window to stay open. A window the
    // reader never chose a language in leaves no key behind, so following the
    // system stays the state of a settings file that was only ever opened.
    function apply() {
        if (page.selected === language.choice)
            return true
        page.error = language.applyChoice(page.selected)
        return page.error === ""
    }

    // The radios are set one by one rather than bound: a bound "checked" stops
    // following after its first click, and a cancelled window would then show
    // the radio of a choice that was never made.
    function show() {
        for (let i = 0; i < options.count; ++i) {
            const button = options.itemAt(i)
            button.checked = button.modelData === page.selected
        }
    }

    // Only the system entry is translated: a reader who cannot read the
    // current language finds their own by its own name.
    function nameOf(code) {
        if (code === "system")
            return qsTr("Follow the system")
        if (code === "zh")
            return "简体中文"
        if (code === "ja")
            return "日本語"
        return "English"
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        Label {
            text: qsTr("Language")
            font.bold: true
        }

        Label {
            Layout.fillWidth: true
            text: qsTr("The window follows the system until a language is chosen here.")
            color: palette.mid
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        ColumnLayout {
            spacing: 2

            Repeater {
                id: options
                objectName: "languageOptions"
                model: language.choices

                RadioButton {
                    required property string modelData

                    text: page.nameOf(modelData)
                    onClicked: page.selected = modelData
                }
            }
        }

        Label {
            Layout.fillWidth: true
            visible: page.error.length > 0
            text: page.error
            color: "#b3261e"
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        Item {
            Layout.fillHeight: true
        }
    }
}
