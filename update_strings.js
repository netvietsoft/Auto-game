const fs = require('fs');

let content = fs.readFileSync('decompiled_jadx/resources/res/values/strings.xml', 'utf8');

// Replace app names
content = content.replace('<string name="app_name">Auto Clicker</string>', '<string name="app_name">NextAI AutoPlay Agent</string>');
content = content.replace('<string name="app_name_emoji">Auto Clicker *</string>', '<string name="app_name_emoji">NextAI AutoPlay Agent 🚀</string>');
content = content.replace('<string name="app_name_with_paid_status">Auto Clicker * (%s)</string>', '<string name="app_name_with_paid_status">NextAI AutoPlay ⚡ (%s)</string>');

fs.writeFileSync('decompiled_apktool/res/values/strings.xml', content, 'utf8');
console.log('Successfully updated decompiled_apktool/res/values/strings.xml, length:', content.length);
