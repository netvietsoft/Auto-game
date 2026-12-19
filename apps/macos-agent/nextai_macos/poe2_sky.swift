// PoE 2 only. Chỉ nhận đúng cửa sổ và bảng Skydive đang điều khiển game.
import AppKit
import ApplicationServices

// Per-invocation switch, with F9 always enabled. Chỉ áp dụng cho lượt gọi này, luôn giữ F9.
let f9Only = CommandLine.arguments.last == "--f9-only"
let arg = Array(CommandLine.arguments.dropLast(f9Only ? 1 : 0))
let operation = arg.count > 1 ? arg[1] : "status"
let expected = arg.count > 2 ? Int32(arg[2]) : nil
let skyID = "com.openai.sky.dive"
let gameID = "com.GGG.PathOfExile2"

// Send machine-readable markers only. Không xuất tiêu đề, nội dung màn hình hay tài khoản.
func report(_ state: String, _ pid: Int32 = 0, _ box: [Int] = []) -> Never {
    let gamePID = NSRunningApplication.runningApplications(withBundleIdentifier:gameID).first?.processIdentifier ?? 0
    let record: [String:Any] = ["state":state,"pid":Int(pid),"game":Int(gamePID),"rect":box]
    let data = try! JSONSerialization.data(withJSONObject:record)
    print(String(decoding:data,as: UTF8.self))
    exit(0)
}
func running(_ bundle:String) -> [NSRunningApplication] {
    // Match bundle identifiers. Đối chiếu mã ứng dụng.
    return NSRunningApplication.runningApplications(withBundleIdentifier:bundle).filter{!$0.isTerminated}
}
func layers() -> [[String:Any]] {
    // Fresh window list. Đọc lại lớp cửa sổ khi chuyển quyền.
    return CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID)
        as? [[String:Any]] ?? []
}
func gameBounds() -> [Int]? {
    // Allow verified resize during a Sky turn. Theo dõi cả khi Skydive phóng to game.
    let games = running(gameID)
    guard games.count == 1, let game = games.first, game.isActive else{return nil}
    // Accept at most one sharing badge, exactly within this game's title bar.
    // Chỉ nhận một biểu tượng chia sẻ đúng vị trí trên thanh tiêu đề của game.
    var badge: [CGFloat]?
    for item in layers() where item["kCGWindowLayer"] as? Int == 0 {
        guard item["kCGWindowOwnerPID"] as? Int == Int(game.processIdentifier),
              let b = item["kCGWindowBounds"] as? [String:CGFloat],
              let x = b["X"],let y = b["Y"],let w = b["Width"],let h = b["Height"] else{return nil}
        if badge == nil && w == 66 && h == 20 {badge = [x,y];continue}
        guard w >= 720,w <= 3840,h >= 400,h <= 2200 else{return nil}
        if let point = badge,point != [x+12,y+4] {return nil}
        return [Int(x),Int(y),Int(w),Int(h)]
    }
    return nil
}
func ax(_ n:AXUIElement, _ k:String) -> AnyObject? {
    // Limit read scope to Skydive UI. Chỉ đọc thành phần giao diện Skydive.
    var value:CFTypeRef?
    return AXUIElementCopyAttributeValue(n,k as CFString,&value) == .success ? value : nil
}
func interrupted() -> Bool {
    // Respect the operator's stop keys. Tôn trọng phím dừng.
    return (f9Only ? [101] : [100,101]).contains{CGEventSource.keyState(.hidSystemState,key:CGKeyCode($0))}
}
if operation == "open" {
    guard running(skyID).isEmpty,gameBounds() != nil,!interrupted(),
          !running("com.openai.codex").isEmpty else {report("unavailable")}
    // Host shortcut. Gọi bảng điều khiển qua phím tắt của ChatGPT.
    for (key,down) in [(59,true),(49,true),(49,false),(59,false)] {
        let ev = CGEvent(keyboardEventSource:nil,virtualKey:CGKeyCode(key),keyDown:down)
        ev?.flags = (key == 59 && !down) ? [] : .maskControl
        ev?.post(tap:.cghidEventTap)
        Thread.sleep(forTimeInterval:0.065)
    }
    Thread.sleep(forTimeInterval:2.5)
}
if operation == "restore" {
    // Restore only the same authenticated foreground game after Sky exits.
    // Chỉ đặt lại cửa sổ game đang ở trước sau khi Skydive thoát.
    guard arg.count == 5, running(skyID).isEmpty, let g = running(gameID).first,
          expected == g.processIdentifier, let bounds = gameBounds(), !interrupted(),
          let x = Int(arg[3]),let y = Int(arg[4]) else{report("unfocused")}
    if bounds == [x,y,960,568] {report("restored",0,bounds)}
    let a = AXUIElementCreateApplication(g.processIdentifier)
    guard let win = ax(a,"AXFocusedWindow"),CFGetTypeID(win) == AXUIElementGetTypeID() else{report("no_window")}
    let w = win as! AXUIElement
    var sz = CGSize(width:960,height:568)
    var pos = CGPoint(x:x,y:y)
    guard let size = AXValueCreate(.cgSize,&sz),let point = AXValueCreate(.cgPoint,&pos),
          AXUIElementSetAttributeValue(w,"AXSize" as CFString,size) == .success,
          g.isActive,AXUIElementSetAttributeValue(w,"AXPosition" as CFString,point) == .success else{report("resize_failed")}
    Thread.sleep(forTimeInterval:0.6)
    guard gameBounds() == [x,y,960,568] else{report("resize_failed")}
    report("restored",0,[x,y,960,568])
}
let skies = running(skyID)
guard skies.count == 1,let app = skies.first else{report(skies.isEmpty ? "closed":"ambiguous",0,gameBounds() ?? [])}
let pid = app.processIdentifier
guard operation == "status" || operation == "open" || expected == pid else{report("ownership_changed")}
let el = AXUIElementCreateApplication(pid)
AXUIElementSetMessagingTimeout(el,0.15)
var stops:[AXUIElement] = []
var fields:[AXUIElement] = []
var blocked = false
var nodes = 0
func visit(_ n:AXUIElement,_ depth:Int) {
    // Do not click consent buttons. Không bấm xác minh hoặc tự cấp quyền.
    nodes += 1
    guard depth < 20, nodes <= 550 else{blocked = true;return}
    let role = ax(n,"AXRole") as? String ?? ""
    if role == "AXTextArea" || role == "AXTextField" {fields.append(n);return}
    if role == "AXButton" || role == "AXMenuButton" {
        let names = ["AXTitle","AXDescription","AXHelp"].compactMap{ax(n,$0) as? String}.map{$0.lowercased()}
        if names.contains(where:{$0.hasPrefix("stop skydive")}) {stops.append(n)}
        if names.contains(where:{$0.hasPrefix("continue") || $0.hasPrefix("resume") || $0.hasPrefix("allow")}) {blocked = true}
    }
    if role == "AXStaticText" {
        let s = (ax(n,"AXValue") as? String ?? "").lowercased()
        if ["usage limit","limit reached","requires permission","out of time","verification required","sign in to"].contains(where:{s.contains($0)}) {blocked = true}
    }
    for ch in ax(n,"AXChildren") as? [AXUIElement] ?? [] {visit(ch,depth+1)}
}
for w in ax(el,"AXWindows") as? [AXUIElement] ?? [] {visit(w,0)}
let boxes = layers().filter{ $0["kCGWindowOwnerPID"] as? Int == Int(pid) }.compactMap{$0["kCGWindowBounds"] as? [String:CGFloat]}
let draft = boxes.contains{$0["Width"] == 509 && $0["Height"] == 116}
let expanded = boxes.contains{$0["Width"] == 509 && ($0["Height"] == 150 || $0["Height"] == 184)}
let game = gameBounds() ?? []
let input = ax(el,"AXFocusedUIElement")
var field:AXUIElement?
if let item = input,CFGetTypeID(item) == AXUIElementGetTypeID() {
    let f = item as! AXUIElement
    if ax(f,"AXRole") as? String == "AXTextArea", ax(f,"AXPlaceholderValue") as? String == "Control computer",
       ax(f,"AXFocused") as? Bool == true {field = f}
}
if operation == "quit" {
    // Only after a stop request on this exact PID. Chỉ thoát tiến trình của lượt vừa dừng.
    guard !blocked,fields.allSatisfy({(ax($0,"AXValue") as? String ?? "").isEmpty}),
          !expanded,app.terminate() else{report("needs_review",pid)}
    report("quitting",pid)
}
if operation == "stop" {
    guard stops.count == 1 else{report("no_stop",pid)}
    guard AXUIElementPerformAction(stops[0],"AXPress" as CFString) == .success else{report("stop_failed",pid)}
    report("stopping",pid)
}
if blocked {report("needs_review",pid,game)}
if game.isEmpty {report("unfocused",pid)}
if operation == "submit" || operation == "retry" {
    // Verify an empty draft, then each inserted chunk. Kiểm tra từng phần trong ô trống của đúng tiến trình.
    guard (draft || operation == "retry"),let f = field,
          let prompt = readLine(),prompt.hasPrefix("Chỉ điều khiển Path of Exile 2 "),prompt.count <= 800 else {report("no_empty_draft",pid)}
    func typeKey(_ code:CGKeyCode,_ s:String = "") {
        // Refuse to type if the focused field or window changes. Mất ô nhập thì dừng ngay.
        guard !interrupted(),gameBounds() == game, !app.isTerminated, ax(f,"AXFocused") as? Bool == true,
              let current = ax(el,"AXFocusedUIElement"),CFEqual(current,f) else{report("focus_lost",pid)}
        for down in [true,false] {
            let e = CGEvent(keyboardEventSource:nil,virtualKey:code,keyDown:down)
            e?.flags = []
            if !s.isEmpty {
                let chars = Array(s.utf16)
                e?.keyboardSetUnicodeString(stringLength:chars.count,unicodeString:chars)
            }
            e?.post(tap:.cghidEventTap)
            Thread.sleep(forTimeInterval:0.055)
        }
    }
    if operation == "retry" {
        guard ax(f,"AXValue") as? String == prompt else{report("draft_changed",pid)}
        typeKey(47)
        Thread.sleep(forTimeInterval:0.5)
        guard ax(f,"AXValue") as? String == prompt+"." else{report("draft_changed",pid)}
        typeKey(36)
        report("retried",pid,game)
    }
    var written = ""
    var todo = prompt[...]
    while !todo.isEmpty {
        guard ax(f,"AXValue") as? String == written else{report("draft_changed",pid)}
        let chunk = String(todo.prefix(14))
        typeKey(0,chunk)
        written += chunk
        todo = todo.dropFirst(chunk.count)
        Thread.sleep(forTimeInterval:0.07)
        if ax(f,"AXValue") as? String != written {Thread.sleep(forTimeInterval:0.25)}
    }
    guard ax(f,"AXValue") as? String == prompt else{report("draft_changed",pid)}
    typeKey(36)
    report("submitted",pid,game)
}
if fields.contains(where:{(ax($0,"AXValue") as? String ?? "") != ""}) ||
    (field.map{(ax($0,"AXValue") as? String ?? "") != ""} ?? false) {report("draft_present",pid,game)}
if draft && field != nil && !expanded {report("empty",pid,game)}
if expanded && !draft && stops.count == 1 && fields.allSatisfy({(ax($0,"AXValue") as? String ?? "").isEmpty}) {
    report("running",pid,game)
}
report("unknown",pid,game)
