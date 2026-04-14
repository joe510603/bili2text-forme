from utils import download_video, download_video_multi
from exAudio import *
from speech2text import *
from downloaders import PlatformDetector

# 支持多平台的命令行工具

def main():
    print("=" * 50)
    print("Bili2text 多平台视频转写工具")
    print("支持: Bilibili, 抖音, 小红书")
    print("=" * 50)
    
    # 获取用户输入
    user_input = input("请输入视频链接或BV号：").strip()
    
    if not user_input:
        print("错误: 输入不能为空")
        return
    
    # 检测平台
    try:
        platform = PlatformDetector.detect(user_input)
        print(f"检测到平台: {platform}")
    except ValueError:
        # 尝试作为BV号处理
        platform = "bilibili"
        print(f"未识别链接，默认使用: Bilibili")
    
    # 下载视频
    print("\n开始下载视频...")
    filename = download_video_multi(user_input)
    
    # 处理音频
    print("\n开始处理音频...")
    foldername = process_audio_split(filename)
    
    # 语音转写
    print("\n开始语音转写...")
    load_whisper("small")
    run_analysis(foldername, prompt="以下是普通话的句子。")
    
    output_path = f"outputs/{foldername}.txt"
    print(f"\n转换完成！输出文件: {output_path}")

if __name__ == "__main__":
    main()
