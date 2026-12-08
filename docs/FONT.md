# 字体许可

`assets/pieces/*.svg`、`assets/board.svg` 以及 `engine/glyphs.py` 里的棋子字形，
是从 **Noto Serif TC SemiBold** 中提取的汉字轮廓。

- 字体项目：https://github.com/notofonts/noto-cjk
- 版权：Copyright (c) 2017-2024 Adobe (http://www.adobe.com/)
- 许可：SIL Open Font License 1.1

完整许可证文本见 [OFL.txt](OFL.txt)。

字体文件本身不包含在本仓库里。`scripts/build_assets.py` 只会在需要重新生成字形时，
临时从 Google Fonts 下载子集到 `build/`（该目录不提交）。
