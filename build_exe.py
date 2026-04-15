"""
PyInstaller 打包脚本
生成独立的 exe 可执行文件
"""
import PyInstaller.__main__
import os

# 项目根目录
project_dir = os.path.dirname(os.path.abspath(__file__))

# PyInstaller 参数
args = [
    'main.py',  # 主程序入口
    '--name=标签条码生成器',  # 程序名称
    '--windowed',  # 使用窗口模式（不显示控制台）
    '--onefile',  # 打包成单个 exe 文件
    '--clean',  # 清理临时文件
    '--noconfirm',  # 不确认覆盖
    
    # 添加数据文件
    f'--add-data={project_dir}/core;core',
    f'--add-data={project_dir}/gui;gui',
    f'--add-data={project_dir}/models;models',
    
    # 隐藏导入（确保所有模块都被包含）
    '--hidden-import=core.barcode_generator',
    '--hidden-import=core.csv_handler',
    '--hidden-import=core.pdf_processor',
    '--hidden-import=core.layout_engine',
    '--hidden-import=gui.canvas_widget',
    '--hidden-import=gui.control_panel',
    '--hidden-import=gui.main_window',
    '--hidden-import=models.bounding_box',
    '--hidden-import=models.config',
    
    # 包含 PIL 和 PyMuPDF 相关模块
    '--hidden-import=PIL',
    '--hidden-import=PIL._imagingtk',
    '--hidden-import=PIL._tkinter_finder',
    '--hidden-import=fitz',
    '--hidden-import=barcode',
    '--hidden-import=barcode.codex',
    '--hidden-import=barcode.ean',
    '--hidden-import=barcode.upc',
    '--hidden-import=barcode.writer',
    
    # 图标（如果有的话）
    # '--icon=icon.ico',
    
    # 输出目录
    f'--distpath={project_dir}/dist',
    f'--workpath={project_dir}/build',
    f'--specpath={project_dir}',
]

print("开始打包...")
print(f"项目目录: {project_dir}")
PyInstaller.__main__.run(args)
print("打包完成！")
