<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="ja" sourcelanguage="en">
<context>
    <name>Backend</name>
    <message>
        <location filename="../app.py" line="374"/>
        <source>Working… {seconds:.1f}s</source>
        <translation>処理中… {seconds:.1f} 秒</translation>
    </message>
    <message>
        <location filename="../app.py" line="456"/>
        <source>Next in {gap}</source>
        <translation>{gap}後に再出題</translation>
    </message>
    <message>
        <location filename="../app.py" line="499"/>
        <location filename="../app.py" line="512"/>
        <source>Could not save the kits file: {error}</source>
        <translation>キットのファイルを保存できませんでした: {error}</translation>
    </message>
    <message>
        <location filename="../app.py" line="527"/>
        <location filename="../app.py" line="543"/>
        <source>Could not save the prompts: {error}</source>
        <translation>プロンプトを保存できませんでした: {error}</translation>
    </message>
    <message>
        <location filename="../app.py" line="575"/>
        <source>The text is about {needed:,} tokens, and {kit} allows {budget:,} of its {window:,}-token context window. Shorten the text, or pick a kit with a larger window.</source>
        <translation>このテキストは約 {needed:,} トークンありますが、{kit} で使えるのは {window:,} トークンの文脈ウィンドウのうち {budget:,} トークンです。テキストを短くするか、より大きなウィンドウのキットを選んでください。</translation>
    </message>
    <message>
        <location filename="../app.py" line="616"/>
        <source>There is nothing to save.</source>
        <translation>保存するものはありません。</translation>
    </message>
    <message>
        <location filename="../app.py" line="619"/>
        <source>Name the topic before saving.</source>
        <translation>保存する前にトピックを入力してください。</translation>
    </message>
    <message>
        <location filename="../app.py" line="626"/>
        <location filename="../app.py" line="634"/>
        <source>Could not save to the library: {error}</source>
        <translation>ナレッジベースに保存できませんでした: {error}</translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="643"/>
        <source>Saved %n point(s).</source>
        <translation>
            <numerusform>%n 個の知識ポイントを保存しました。</numerusform>
        </translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="645"/>
        <source>Skipped %n already stored.</source>
        <translation>
            <numerusform>%n 個は既に保存済みのため飛ばしました。</numerusform>
        </translation>
    </message>
    <message>
        <location filename="../app.py" line="693"/>
        <source>Could not save the rating: {error}</source>
        <translation>評価を保存できませんでした：{error}</translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="850"/>
        <source>%n minute(s)</source>
        <translation>
            <numerusform>%n 分</numerusform>
        </translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="852"/>
        <source>%n hour(s)</source>
        <translation>
            <numerusform>%n 時間</numerusform>
        </translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="853"/>
        <source>%n day(s)</source>
        <translation>
            <numerusform>%n 日</numerusform>
        </translation>
    </message>
    <message>
        <location filename="../app.py" line="881"/>
        <source>Extraction stopped.</source>
        <translation>抽出を停止しました。</translation>
    </message>
    <message numerus="yes">
        <location filename="../app.py" line="890"/>
        <source>%n point(s) ready to save.</source>
        <translation>
            <numerusform>保存待ちの知識ポイントが %n 個あります。</numerusform>
        </translation>
    </message>
    <message>
        <location filename="../app.py" line="894"/>
        <source>The model found no knowledge points.</source>
        <translation>モデルは知識ポイントを見つけられませんでした。</translation>
    </message>
</context>
<context>
    <name>ChatPage</name>
    <message>
        <location filename="../qml/ChatPage.qml" line="42"/>
        <location filename="../qml/ChatPage.qml" line="144"/>
        <source>New chat</source>
        <translation>新しいチャット</translation>
    </message>
    <message>
        <location filename="../qml/ChatPage.qml" line="85"/>
        <source>Ask a question to start.</source>
        <translation>質問すると始まります。</translation>
    </message>
    <message>
        <location filename="../qml/ChatPage.qml" line="99"/>
        <source>Ask a question</source>
        <translation>質問を入力</translation>
    </message>
    <message>
        <location filename="../qml/ChatPage.qml" line="118"/>
        <source>Stop</source>
        <translation>停止</translation>
    </message>
    <message>
        <location filename="../qml/ChatPage.qml" line="118"/>
        <source>Send</source>
        <translation>送信</translation>
    </message>
    <message>
        <location filename="../qml/ChatPage.qml" line="148"/>
        <source>Discard this conversation?</source>
        <translation>この会話を破棄しますか？</translation>
    </message>
</context>
<context>
    <name>CommonSettings</name>
    <message>
        <location filename="../qml/settings/CommonSettings.qml" line="49"/>
        <source>Follow the system</source>
        <translation>システムに従う</translation>
    </message>
    <message>
        <location filename="../qml/settings/CommonSettings.qml" line="62"/>
        <source>Language</source>
        <translation>言語</translation>
    </message>
    <message>
        <location filename="../qml/settings/CommonSettings.qml" line="68"/>
        <source>The window follows the system until a language is chosen here.</source>
        <translation>ここで言語を選ぶまで、ウィンドウはシステムに従います。</translation>
    </message>
</context>
<context>
    <name>ExtractPage</name>
    <message>
        <location filename="../qml/ExtractPage.qml" line="54"/>
        <source>The data file could not be opened: %1</source>
        <translation>データファイルを開けませんでした: %1</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="65"/>
        <source>Prompt</source>
        <translation>プロンプト</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="83"/>
        <source>Edit…</source>
        <translation>編集…</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="110"/>
        <source>Topic</source>
        <translation>トピック</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="116"/>
        <source>What this text is about</source>
        <translation>このテキストの内容</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="138"/>
        <source>Paste the text to split into knowledge points</source>
        <translation>知識ポイントに分けるテキストを貼り付け</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="144"/>
        <source>Stop</source>
        <translation>停止</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="144"/>
        <source>Extract</source>
        <translation>抽出</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="162"/>
        <source>Points</source>
        <translation>知識ポイント</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="168"/>
        <source>%1 to save</source>
        <translation>保存待ち %1 件</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="170"/>
        <source>%1 in the library</source>
        <translation>ナレッジベースに %1 件</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="238"/>
        <source>Drop</source>
        <translation>捨てる</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="249"/>
        <source>Nothing yet. Paste a passage on the left and press Extract.</source>
        <translation>まだ何もありません。左に文章を貼り付けて「抽出」を押してください。</translation>
    </message>
    <message>
        <location filename="../qml/ExtractPage.qml" line="266"/>
        <source>Save</source>
        <translation>保存</translation>
    </message>
</context>
<context>
    <name>KitSettings</name>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="129"/>
        <source>Add</source>
        <translation>追加</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="135"/>
        <source>Duplicate</source>
        <translation>複製</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="142"/>
        <source>Remove</source>
        <translation>削除</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="166"/>
        <source>Name</source>
        <translation>名前</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="172"/>
        <source>Name of this kit</source>
        <translation>このキットの名前</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="177"/>
        <source>Base URL</source>
        <translation>ベース URL</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="189"/>
        <source>API key</source>
        <translation>API キー</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="195"/>
        <source>Any value works for local servers</source>
        <translation>ローカルサーバーなら任意の値で構いません</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="201"/>
        <source>Model</source>
        <translation>モデル</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="212"/>
        <source>Context window</source>
        <translation>文脈ウィンドウ</translation>
    </message>
    <message>
        <location filename="../qml/settings/KitSettings.qml" line="218"/>
        <source>0 hides the percentage</source>
        <translation>0 を入れると割合を表示しません</translation>
    </message>
</context>
<context>
    <name>Main</name>
    <message>
        <location filename="../qml/Main.qml" line="32"/>
        <source>Settings</source>
        <translation>設定</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="35"/>
        <source>Settings…</source>
        <translation>設定…</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="45"/>
        <location filename="../qml/Main.qml" line="105"/>
        <source>Kit</source>
        <translation>キット</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="90"/>
        <source>Edit kits…</source>
        <translation>キットを編集…</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="123"/>
        <source>Review</source>
        <translation>復習</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="127"/>
        <source>Extract</source>
        <translation>抽出</translation>
    </message>
    <message>
        <location filename="../qml/Main.qml" line="131"/>
        <source>Chat</source>
        <translation>チャット</translation>
    </message>
</context>
<context>
    <name>MessageBubble</name>
    <message>
        <location filename="../qml/MessageBubble.qml" line="54"/>
        <source>You</source>
        <translation>あなた</translation>
    </message>
    <message>
        <location filename="../qml/MessageBubble.qml" line="55"/>
        <source>Assistant</source>
        <translation>アシスタント</translation>
    </message>
    <message>
        <location filename="../qml/MessageBubble.qml" line="55"/>
        <source>Error</source>
        <translation>エラー</translation>
    </message>
    <message>
        <location filename="../qml/MessageBubble.qml" line="79"/>
        <source>Thinking…</source>
        <translation>思考中…</translation>
    </message>
    <message>
        <location filename="../qml/MessageBubble.qml" line="79"/>
        <source>Reasoning</source>
        <translation>推論</translation>
    </message>
</context>
<context>
    <name>PromptSettings</name>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="135"/>
        <source>%1 (built-in)</source>
        <translation>%1（組み込み）</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="146"/>
        <source>Add</source>
        <translation>追加</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="152"/>
        <source>Duplicate</source>
        <translation>複製</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="159"/>
        <source>Remove</source>
        <translation>削除</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="182"/>
        <source>Name</source>
        <translation>名前</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="189"/>
        <source>Name of this prompt</source>
        <translation>このプロンプトの名前</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="195"/>
        <source>Instructions</source>
        <translation>指示</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="205"/>
        <source>What the model should do with the pasted text</source>
        <translation>貼り付けたテキストをモデルがどう扱うか</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="212"/>
        <source>This prompt came with the program, so it cannot be changed and is updated with each version.</source>
        <translation>このプロンプトはプログラムに付属するもので、変更はできず、バージョンごとに更新されます。</translation>
    </message>
    <message>
        <location filename="../qml/settings/PromptSettings.qml" line="215"/>
        <source>Use Duplicate to start your own copy.</source>
        <translation>「複製」で自分のコピーを作れます。</translation>
    </message>
</context>
<context>
    <name>ReviewPage</name>
    <message>
        <location filename="../qml/ReviewPage.qml" line="48"/>
        <source>The data file could not be opened: %1</source>
        <translation>データファイルを開けませんでした: %1</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="57"/>
        <source>The library is empty. Save a few points on the Extract page first.</source>
        <translation>ナレッジベースは空です。まず「抽出」ページでいくつか知識ポイントを保存してください。</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="69"/>
        <source>Nothing is due right now.</source>
        <translation>今は復習する問題がありません。</translation>
    </message>
    <message numerus="yes">
        <location filename="../qml/ReviewPage.qml" line="70"/>
        <source>%n point(s) due</source>
        <translation>
            <numerusform>復習待ち %n 件</numerusform>
        </translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="78"/>
        <source>Start</source>
        <translation>開始</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="100"/>
        <source>Next point in %1</source>
        <translation>次の問題まで %1</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="108"/>
        <source>The next point is due in about %1.</source>
        <translation>次の問題は約 %1後に出ます。</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="116"/>
        <source>Take one now</source>
        <translation>今すぐ出題</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="156"/>
        <source>Show answer</source>
        <translation>答えを表示</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="187"/>
        <source>Remember</source>
        <translation>覚えた</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="194"/>
        <source>Unsure</source>
        <translation>あいまい</translation>
    </message>
    <message>
        <location filename="../qml/ReviewPage.qml" line="201"/>
        <source>Forgot</source>
        <translation>忘れた</translation>
    </message>
</context>
<context>
    <name>SettingsDialog</name>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="30"/>
        <source>Settings</source>
        <translation>設定</translation>
    </message>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="86"/>
        <source>Common</source>
        <translation>一般</translation>
    </message>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="86"/>
        <source>Kits</source>
        <translation>キット</translation>
    </message>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="86"/>
        <source>Prompts</source>
        <translation>プロンプト</translation>
    </message>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="137"/>
        <source>Cancel</source>
        <translation>キャンセル</translation>
    </message>
    <message>
        <location filename="../qml/settings/SettingsDialog.qml" line="143"/>
        <source>OK</source>
        <translation>OK</translation>
    </message>
</context>
</TS>
