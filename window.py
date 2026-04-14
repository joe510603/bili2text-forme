import ttkbootstrap as ttk
from ttkbootstrap.constants import *
import webbrowser
import re
import sys
import os
import threading
from tkinter import filedialog
from utils import download_video, download_video_multi
from exAudio import convert_flv_to_mp3, split_mp3, process_audio_split, process_local_media
from downloaders import PlatformDetector

speech_to_text = None  # 模型实例

def is_cuda_available(whisper):
    return whisper.torch.cuda.is_available()

def open_popup(text, title="提示"):

    popup = ttk.Toplevel()
    popup.title(title)
    popup.geometry("300x150")
    popup.update_idletasks()
    x = (popup.winfo_screenwidth() - popup.winfo_reqwidth()) // 2
    y = (popup.winfo_screenheight() - popup.winfo_reqheight()) // 2
    popup.geometry("+%d+%d" % (x, y))
    label = ttk.Label(popup, text=text)
    label.pack(pady=10)
    user_choice = ttk.StringVar()

    def on_confirm():
        user_choice.set("confirmed")
        popup.destroy()
    confirm_button = ttk.Button(popup, text="确定", style="primary.TButton", command=on_confirm)
    confirm_button.pack(side=LEFT, padx=10, pady=10)

    def on_cancel():
        user_choice.set("cancelled")
        popup.destroy()
    cancel_button = ttk.Button(popup, text="取消", style="outline-danger.TButton", command=on_cancel)
    cancel_button.pack(side=RIGHT, padx=10, pady=10)
    popup.wait_window()
    return user_choice.get()

def show_log(text, state="INFO"):

    log_text.config(state="normal")
    log_text.insert(END, f"[LOG][{state}] {text}\n")
    log_text.config(state="disabled")

def on_submit_click():
    global speech_to_text
    if speech_to_text is None:
        print("Whisper未加载！请点击加载Whisper按钮。")
        return
    video_link = video_link_entry.get()
    if not video_link:
        print("视频链接不能为空！")
        return
    if open_popup("是否确定生成？可能耗费时间较长", title="提示") == "cancelled":
        return
    
    # 检测平台
    selected_platform = platform_var.get()
    if selected_platform == "自动检测":
        try:
            platform = PlatformDetector.detect(video_link)
            print(f"自动检测到平台: {platform}")
        except ValueError:
            # 尝试作为BV号处理
            platform = "bilibili"
            print(f"未识别链接，默认使用: Bilibili")
    else:
        platform = selected_platform
        print(f"选择平台: {platform}")
    
    # 提取视频ID/URL
    video_id = video_link.strip()
    thread = threading.Thread(target=process_video, args=(video_id, platform))
    thread.start()

def process_video(video_input, platform):
    print("=" * 10)
    print(f"正在下载视频 ({platform})...")
    try:
        file_identifier = download_video_multi(video_input)
    except Exception as e:
        print(f"下载失败: {e}")
        return

    print("=" * 10)
    print("正在分割音频...")
    # 使用音频模块处理
    folder_name = process_audio_split(file_identifier)
    print("=" * 10)
    print("正在转换文本（可能耗时较长）...")
    speech_to_text.run_analysis(folder_name,
        prompt="以下是普通话的句子。这是一个关于{}的视频。".format(file_identifier))
    output_path = f"outputs/{folder_name}.txt"
    print("转换完成！", output_path)


def process_local_video(file_path):
    """处理本地视频文件转文字"""
    print("=" * 10)
    print(f"正在处理本地文件: {file_path}")
    try:
        folder_name = process_local_media(file_path)
        print("=" * 10)
        print("正在转换文本（可能耗时较长）...")
        video_name = os.path.splitext(os.path.basename(file_path))[0]
        speech_to_text.run_analysis(folder_name,
            prompt="以下是普通话的句子。这是一个关于{}的媒体文件。".format(video_name))
        output_path = f"outputs/{folder_name}.txt"
        print("转换完成！", output_path)
    except Exception as e:
        print(f"处理失败: {e}")

def on_generate_again_click():
    print("再次生成...")
    print(open_popup("是否再次生成？"))

def on_clear_log_click():
    # 临时恢复原始 stdout/stderr，避免清空期间的输出被重定向回 log_text
    try:
        sys.stdout = _orig_stdout
        sys.stderr = _orig_stderr
    except NameError:
        # 如果还没初始化原始对象，跳过
        pass
    try:
        log_text.config(state="normal")
        log_text.delete('1.0', END)
        log_text.config(state="disabled")
    finally:
        # 重新启用重定向（如果之前启用了）
        try:
            redirect_system_io()
        except Exception:
            # 避免在清空日志时抛出异常导致界面卡住
            pass

def on_show_result_click():
    print("这里是结果...")

def on_select_model():
    selected_model = model_var.get()
    print(f"选中的模型: {selected_model}")
    print("请点击加载Whisper按钮加载模型！")

def on_confirm_model_click():
    selected_model = model_var.get()
    print(f"确认的模型: {selected_model}")
    print("请点击加载Whisper按钮加载模型！")

def load_whisper_model():
    global speech_to_text
    import speech2text
    speech_to_text = speech2text
    speech_to_text.load_whisper(model=model_var.get())
    msg = "CUDA加速已启用" if is_cuda_available(speech_to_text.whisper) else "使用CPU计算"
    print("加载Whisper成功！", msg)

def open_github_link(event=None):
    webbrowser.open_new("https://github.com/lanbinshijie/bili2text")

def redirect_system_io():
    global _orig_stdout, _orig_stderr
    # 仅在首次调用时保存原始 stdout/stderr
    if '_orig_stdout' not in globals():
        _orig_stdout = sys.stdout
        _orig_stderr = sys.stderr

    class StdoutRedirector:
        def __init__(self):
            self._buffer = ""
        def write(self, message, state="INFO"):
            if not message:
                return
            # 跳过进度信息
            if "Speed" in message:
                return
            self._buffer += message
            # 只在遇到换行时写入完整行，避免把片段拆成多行日志
            while "\n" in self._buffer:
                line, self._buffer = self._buffer.split("\n", 1)
                if line.strip():
                    try:
                        log_text.config(state="normal")
                        log_text.insert(END, f"[LOG][{state}] {line}\n")
                        log_text.config(state="disabled")
                        log_text.see(END)
                    except Exception:
                        # 如果 UI 还没准备好，回退写到原始 stdout，避免丢失日志或递归
                        try:
                            _orig_stdout.write(line + "\n")
                        except Exception:
                            pass
        def flush(self):
            if self._buffer.strip():
                try:
                    log_text.config(state="normal")
                    log_text.insert(END, f"[LOG][INFO] {self._buffer}\n")
                    log_text.config(state="disabled")
                    log_text.see(END)
                except Exception:
                    try:
                        _orig_stdout.write(self._buffer + "\n")
                    except Exception:
                        pass
            self._buffer = ""

    # 安装重定向器
    sys.stdout = StdoutRedirector()
    sys.stderr = StdoutRedirector()

def main():
    global video_link_entry, log_text, model_var, platform_var, local_video_path
    app = ttk.Window("Bili2Text - 多平台音视频转写工具", themename="litera")
    app.geometry("820x540")
    app.iconbitmap("favicon.ico")
    local_video_path = {"path": ""}
    ttk.Label(app, text="Bili2Text - 多平台音视频转写工具", font=("Helvetica", 16)).pack(pady=10)
    
    # 平台选择
    platform_frame = ttk.Frame(app)
    platform_frame.pack(fill=X, padx=20, pady=5)
    ttk.Label(platform_frame, text="选择平台:").pack(side=LEFT, padx=5)
    platform_var = ttk.StringVar(value="自动检测")
    platform_combobox = ttk.Combobox(platform_frame, textvariable=platform_var, 
                                      values=["自动检测", "bilibili", "douyin", "xiaohongshu"],
                                      state="readonly", width=15)
    platform_combobox.pack(side=LEFT, padx=5)
    
    video_link_frame = ttk.Frame(app)
    video_link_entry = ttk.Entry(video_link_frame)
    video_link_entry.pack(side=LEFT, expand=YES, fill=X)
    load_whisper_button = ttk.Button(video_link_frame, text="加载Whisper", command=load_whisper_model, bootstyle="success-outline")
    load_whisper_button.pack(side=RIGHT, padx=5)
    submit_button = ttk.Button(video_link_frame, text="下载视频", command=on_submit_click)
    submit_button.pack(side=RIGHT, padx=5)
    video_link_frame.pack(fill=X, padx=20, pady=5)

    # 本地媒体选择区域（支持视频和音频）
    local_video_frame = ttk.Frame(app)
    local_video_label = ttk.Label(local_video_frame, text="本地媒体:")
    local_video_label.pack(side=LEFT, padx=5)
    local_video_display = ttk.Label(local_video_frame, text="未选择文件", foreground="gray")
    local_video_display.pack(side=LEFT, expand=YES, fill=X)

    def on_select_local_video():
        file_path = filedialog.askopenfilename(
            title="选择本地媒体文件（视频或音频）",
            filetypes=[
                ("视频文件", "*.mp4 *.avi *.mkv *.flv *.mov *.wmv *.webm *.mpg *.mpeg *.3gp"),
                ("音频文件", "*.mp3 *.wav *.m4a *.flac *.aac *.ogg *.wma *.aiff *.ape *.opus"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            local_video_path["path"] = file_path
            filename = os.path.basename(file_path)
            local_video_display.config(text=filename, foreground="black")
            print(f"已选择本地视频: {file_path}")
        else:
            local_video_path["path"] = ""
            local_video_display.config(text="未选择文件", foreground="gray")

    select_local_button = ttk.Button(local_video_frame, text="选择本地文件", command=on_select_local_video, bootstyle="info-outline")
    select_local_button.pack(side=RIGHT, padx=5)

    def on_submit_local_click():
        global speech_to_text
        if speech_to_text is None:
            print("Whisper未加载！请点击加载Whisper按钮。")
            return
        file_path = local_video_path["path"]
        if not file_path:
            print("请先选择本地媒体文件！")
            return
        if open_popup("是否确定生成？可能耗费时间较长", title="提示") == "cancelled":
            return
        thread = threading.Thread(target=process_local_video, args=(file_path,))
        thread.start()

    local_submit_button = ttk.Button(local_video_frame, text="转换本地文件", command=on_submit_local_click, bootstyle="warning")
    local_submit_button.pack(side=RIGHT, padx=5)
    local_video_frame.pack(fill=X, padx=20, pady=5)

    log_text = ttk.ScrolledText(app, height=10, state="disabled")
    log_text.pack(padx=20, pady=10, fill=BOTH, expand=YES)
    
    controls_frame = ttk.Frame(app)
    controls_frame.pack(fill=X, padx=20)
    generate_button = ttk.Button(controls_frame, text="再次生成", command=on_generate_again_click)
    generate_button.pack(side=LEFT, padx=10, pady=10)
    show_result_button = ttk.Button(controls_frame, text="展示结果", command=on_show_result_click, bootstyle="success-outline")
    show_result_button.pack(side=LEFT, padx=10, pady=10)
    
    model_var = ttk.StringVar(value="medium")
    model_combobox = ttk.Combobox(controls_frame, textvariable=model_var, values=["tiny", "small", "medium", "large"])
    model_combobox.pack(side=LEFT, padx=10, pady=10)
    model_combobox.set("small")
    
    confirm_model_button = ttk.Button(controls_frame, text="确认模型", command=on_confirm_model_click, bootstyle="primary-outline")
    confirm_model_button.pack(side=LEFT, padx=10, pady=10)
    
    clear_log_button = ttk.Button(controls_frame, text="清空日志", command=on_clear_log_click, bootstyle=DANGER)
    clear_log_button.pack(side=LEFT, padx=10, pady=10)
    
    footer_frame = ttk.Frame(app)
    footer_frame.pack(side=BOTTOM, fill=X)
    author_label = ttk.Label(footer_frame, text="作者：Lanbin")
    author_label.pack(side=LEFT, padx=10, pady=10)
    version_var = ttk.StringVar(value="3.1.0")
    version_label = ttk.Label(footer_frame, text="版本 " + version_var.get() + "  |  支持本地音频", foreground="gray")
    version_label.pack(side=LEFT, padx=10, pady=10)
    github_link = ttk.Label(footer_frame, text="开源仓库", cursor="hand2", bootstyle=PRIMARY)
    github_link.pack(side=LEFT, padx=10, pady=10)
    github_link.bind("<Button-1>", open_github_link)
    
    redirect_system_io()
    app.mainloop()

if __name__ == "__main__":
    main()
