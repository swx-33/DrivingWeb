from flask import Flask, render_template, request, jsonify, send_from_directory
import sqlite3
import os
import datetime
from collections import Counter

app = Flask(__name__)

# 配置项
UPLOAD_FOLDER = 'alerts'       # 图片保存文件夹
DB_NAME = 'driving_log.db'     # 数据库文件名
MAX_SHOW_RECORDS = 30          # 网页上最多显示多少条记录 (可修改)

# 确保图片目录存在
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# 初始化数据库
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS records
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  danger_type TEXT,
                  timestamp TEXT,
                  image_path TEXT)''')
    conn.commit()
    conn.close()

# 启动时初始化数据库
init_db()

@app.route('/')
def index():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # 获取统计数据 (基于所有历史记录)
    c.execute("SELECT danger_type FROM records")
    records = c.fetchall()
    types = [r[0] for r in records]
    type_counts = dict(Counter(types))

    # 获取最近 N 条记录 (用于照片墙展示)
    # ORDER BY id DESC 表示按时间倒序，LIMIT 限制数量
    c.execute(f"SELECT danger_type, timestamp, image_path FROM records ORDER BY id DESC LIMIT 20")
    recent_alerts = c.fetchall()

    # 获取总数
    total = len(types)

    conn.close()

    # 生成智能建议
    suggestions = []
    if total == 0:
        suggestions.append("暂无数据，请开始驾驶测试！")
    else:
        if type_counts.get('使用手机', 0) > 2:
            suggestions.append("📱 检测到您频繁使用手机，建议驾驶时开启免打扰模式。")
        if type_counts.get('疲劳驾驶', 0) > 1 or type_counts.get('打哈欠', 0) > 2:
            suggestions.append("😴 您出现了疲劳迹象，建议立即休息或通风提神。")
        if type_counts.get('分心驾驶', 0) > 3:
            suggestions.append("👀 视线经常偏离前方，请专注路况。")
        if not suggestions:
            suggestions.append("🌟 驾驶习惯良好，继续保持！")

    return render_template('index.html',
                           counts=type_counts,
                           recent_alerts=recent_alerts,
                           suggestions=suggestions,
                           total=total)

@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return "No file", 400

    file = request.files['file']
    danger_type = request.form.get('danger_type')
    timestamp = request.form.get('timestamp')

    if file.filename == '':
        return "No selected file", 400

    # 1. 确保 alerts 文件夹存在
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    # 2. 生成安全的文件名 (时间戳_原文件名)
    # 防止文件名冲突，确保唯一性
    safe_filename = f"{timestamp}_{file.filename}"
    file_path = os.path.join(UPLOAD_FOLDER, safe_filename)

    try:
        # 3. 保存文件到硬盘
        file.save(file_path)

        # 🔑 关键修复：构建供网页访问的 URL 路径
        # 必须以 / 开头，格式为：/alerts/文件名.jpg
        db_path = f"/{UPLOAD_FOLDER}/{safe_filename}"

        # 4. 存入数据库
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT INTO records (danger_type, timestamp, image_path) VALUES (?, ?, ?)",
                  (danger_type, timestamp, db_path))
        conn.commit()
        conn.close()

        print(f"✅ 收到上传：{danger_type} -> {db_path}")
        return "OK", 200

    except Exception as e:
        print(f"❌ 保存失败：{e}")
        return "Error", 500

# 🔑 新增路由：专门处理图片访问请求
# 当浏览器请求 /alerts/xxx.jpg 时，由这个函数处理
@app.route('/alerts/<filename>')
def serve_alert_image(filename):
    # send_from_directory 会安全地从指定文件夹发送文件
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == '__main__':
    print("🚀 服务已启动！")
    print("🌐 请在浏览器访问: http://192.168.16.228:5000/")
    print(f"📸 图片将保存在: {os.path.abspath(UPLOAD_FOLDER)}")
    # debug=False 生产环境推荐，如果需要自动重载代码可改为 True
    app.run(host='0.0.0.0', port=5000, debug=False)