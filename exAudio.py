from moviepy.editor import VideoFileClip
from pydub import AudioSegment
import os
import time
import subprocess

def check_video_integrity(file_path):
    """使用 FFmpeg 验证视频文件完整性"""
    result = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', file_path, '-f', 'null', '-'],
        stderr=subprocess.PIPE,
        text=True
    )
    # 只检查真正的错误，忽略 DTS/时间戳警告
    real_errors = [line for line in result.stderr.splitlines() if 'error' in line.lower() and 'dts' not in line.lower()]
    if real_errors:
        print(f"视频文件可能损坏: {file_path}")
        print(f"FFmpeg 错误信息: {real_errors}")
        return False
    return True

def convert_flv_to_mp3(name, target_name=None, folder='bilibili_video'):
    # 先尝试直接拼接 .mp4
    input_path = f'{folder}/{name}.mp4'
    if not os.path.exists(input_path):
        # 如果不存在，尝试在文件夹下查找视频文件
        dir_path = f'{folder}/{name}'
        if os.path.isdir(dir_path):
            for file in os.listdir(dir_path):
                if file.endswith(('.mp4', '.flv', '.mkv', '.avi')):
                    input_path = os.path.join(dir_path, file)
                    break
            else:
                raise FileNotFoundError(f"目录下未找到视频文件: {dir_path}")
        else:
            raise FileNotFoundError(f"视频文件不存在: {input_path}")
    if not check_video_integrity(input_path):
        raise ValueError(f"视频文件损坏: {input_path}")
    # 提取视频中的音频并保存为 MP3 到 audio/conv 目录
    clip = VideoFileClip(input_path)
    audio = clip.audio
    os.makedirs("audio/conv", exist_ok=True)
    output_name = target_name if target_name else name
    audio.write_audiofile(f"audio/conv/{output_name}.mp3")

def convert_local_video_to_mp3(file_path, target_name=None, folder='local_video'):
    """将本地视频文件转换为MP3音频"""
    import shutil
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"视频文件不存在: {file_path}")

    if not check_video_integrity(file_path):
        raise ValueError(f"视频文件损坏: {file_path}")

    # 确定输出路径
    os.makedirs(f"{folder}/conv", exist_ok=True)
    output_name = target_name if target_name else os.path.splitext(os.path.basename(file_path))[0]
    output_path = f"{folder}/conv/{output_name}.mp3"

    # 提取音频
    clip = VideoFileClip(file_path)
    audio = clip.audio
    audio.write_audiofile(output_path)
    print(f"本地视频已转换: {output_path}")
    return output_name, output_path


def split_mp3(filename, folder_name, slice_length=45000, target_folder="audio/slice"):
    audio = AudioSegment.from_mp3(filename)
    total_slices = (len(audio)+ slice_length - 1) // slice_length
    target_dir = os.path.join(target_folder, folder_name)
    os.makedirs(target_dir, exist_ok=True)
    for i in range(total_slices):
        start = i * slice_length
        end = start + slice_length
        slice_audio = audio[start:end]
        slice_path = os.path.join(target_dir, f"{i+1}.mp3")
        slice_audio.export(slice_path, format="mp3")
        print(f"Slice {i+1} saved: {slice_path}")

def process_audio_split(name):
    # 生成唯一文件夹名，并依次调用转换和分割函数
    folder_name = time.strftime('%Y%m%d%H%M%S')
    convert_flv_to_mp3(name, target_name=folder_name)
    conv_path = f"audio/conv/{folder_name}.mp3"
    if not os.path.exists(conv_path):
        raise FileNotFoundError(f"转换后的音频文件不存在: {conv_path}")
    split_mp3(conv_path, folder_name)
    return folder_name


def process_local_audio_split(file_path):
    """处理本地视频文件，生成唯一文件夹名，依次调用转换和分割函数"""
    folder_name = time.strftime('%Y%m%d%H%M%S')
    video_name = os.path.splitext(os.path.basename(file_path))[0]
    output_name = f"local_{folder_name}"

    # 使用本地视频转换函数
    convert_local_video_to_mp3(file_path, target_name=output_name, folder='local_video')
    conv_path = f"local_video/conv/{output_name}.mp3"
    if not os.path.exists(conv_path):
        raise FileNotFoundError(f"转换后的音频文件不存在: {conv_path}")
    split_mp3(conv_path, output_name, target_folder="audio/slice")
    return output_name


# ============================================================
# 本地音频文件处理（无需视频转换）
# ============================================================

AUDIO_EXTENSIONS = {
    '.mp3', '.wav', '.m4a', '.flac', '.aac',
    '.ogg', '.wma', '.aiff', '.ape', '.opus'
}
VIDEO_EXTENSIONS = {
    '.mp4', '.avi', '.mkv', '.flv', '.mov',
    '.wmv', '.webm', '.mpg', '.mpeg', '.3gp'
}


def process_local_media(file_path):
    """
    处理本地音/视频文件，返回切片文件夹名。
    支持纯音频文件（直接分割）和视频文件（提取音频后分割）。
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    folder_name = time.strftime('%Y%m%d%H%M%S')
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    if len(base_name) > 40:
        base_name = base_name[:40]
    output_name = f"local_{folder_name}_{base_name}"
    ext = os.path.splitext(file_path)[1].lower()

    os.makedirs("local_media/conv", exist_ok=True)

    if ext in AUDIO_EXTENSIONS:
        print(f"检测为音频文件: {ext}")
        conv_path = f"local_media/conv/{output_name}.mp3"
        _convert_audio_to_mp3(file_path, conv_path)
    elif ext in VIDEO_EXTENSIONS:
        print(f"检测为视频文件: {ext}，正在提取音频...")
        conv_path = f"local_media/conv/{output_name}.mp3"
        _extract_audio_from_video(file_path, conv_path)
    else:
        raise ValueError(
            f"不支持的文件格式: {ext}，"
            f"支持音频: {', '.join(sorted(AUDIO_EXTENSIONS))}，"
            f"支持视频: {', '.join(sorted(VIDEO_EXTENSIONS))}"
        )

    if not os.path.exists(conv_path):
        raise FileNotFoundError(f"转换后的音频文件不存在: {conv_path}")

    print(f"音频转换完成，正在分割...")
    split_mp3(conv_path, output_name, target_folder="audio/slice")
    return output_name


def _convert_audio_to_mp3(input_path, output_path):
    """将任意音频格式转换为 MP3（通过 pydub + ffmpeg）"""
    audio = AudioSegment.from_file(input_path)
    audio.export(output_path, format="mp3")
    print(f"音频转换完成: {output_path}")


def _extract_audio_from_video(input_path, output_path):
    """从视频文件中提取音频并转换为 MP3"""
    clip = VideoFileClip(input_path)
    audio = clip.audio
    audio.write_audiofile(output_path)
    print(f"音频提取完成: {output_path}")

