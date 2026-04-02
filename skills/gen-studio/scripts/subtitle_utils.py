import json, subprocess, sys, os

def find_chinese_font():
    """Find a Chinese font on the system. Returns font path or raises."""
    result = subprocess.run(['fc-list', ':lang=zh', '-f', '%{file}\n'], capture_output=True, text=True)
    fonts = [f.strip() for f in result.stdout.strip().split('\n') if f.strip()]
    for preferred in ['wqy-zenhei', 'wqy-microhei', 'NotoSansCJK', 'NotoSans']:
        for f in fonts:
            if preferred.lower() in f.lower():
                return f
    if fonts:
        return fonts[0]
    raise RuntimeError("No Chinese font found")

def burn_subtitles(input_video, subtitle_data, output_path):
    """Burn subtitles into video.
    subtitle_data: [{"start": 0, "end": 3, "text": "你好"}]
    """
    font = find_chinese_font()
    filters = []
    for sub in subtitle_data:
        t = sub['text'].replace("'", "\\'").replace(":", "\\:").replace("\\", "\\\\")
        f = f"drawtext=fontfile={font}:text='{t}':fontsize=36:fontcolor=white:borderw=2:bordercolor=black:x=(w-text_w)/2:y=h-80:enable='between(t\\,{sub['start']}\\,{sub['end']})'"
        filters.append(f)
    
    vf = ','.join(filters)
    cmd = ['ffmpeg', '-y', '-i', input_video, '-vf', vf, '-c:v', 'libx264', '-crf', '23', '-c:a', 'copy', output_path]
    subprocess.run(cmd, capture_output=True, check=True)

if __name__ == '__main__':
    # Self test: generate 3s black video, burn one subtitle, verify, cleanup
    test_video = '/tmp/subtitle_test.mp4'
    test_out = '/tmp/subtitle_test_out.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'color=c=black:s=640x360:d=3', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '3', '-c:v', 'libx264', '-c:a', 'aac', test_video], capture_output=True)
    burn_subtitles(test_video, [{'start': 0.5, 'end': 2.5, 'text': '测试字幕'}], test_out)
    assert os.path.exists(test_out), 'Subtitle test failed'
    os.remove(test_video)
    os.remove(test_out)
    print('OK')
