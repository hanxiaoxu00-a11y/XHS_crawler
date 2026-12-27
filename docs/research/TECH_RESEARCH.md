# Phase 1 公开资料调研

2026-12-27。静态研究，未登录、未采集、未复用代码。以下结论限定于链接中的版本。

## 1.1 Weibo Crawler

[README · 110cdba](https://github.com/dataabc/weibo-crawler/blob/110cdba65f7e8085f181d88b43cb917bcd388a87/README.md) 的程序设置和定期采集章节支持以下设计。

- 账号可用 ID 列表或文本文件提供，每个账号可单设日期。
- 历史扫描指定起始页和起始日期。增量可以滚动回看最近若干天，或按账号记住上次日期。
- 原创、转发的图片和视频分别开关，Markdown 归档后可检查媒体缺失、空文件和明显损坏。
- 建议借鉴独立进度和媒体校验。小红书分页另验，扫描中断时保留上次完整进度，重叠部分按笔记 ID 去重。

## 1.1 XHS-Downloader

固定版本 [798efad 的 README](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/README.md) 说明了链接批量提取、下载记录、断点续传。以下逐项对应源码。

- [笔记](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/source/application/explore.py) 分取 noteId、title、desc、作者 ID、发布时间与更新时间。适合按发布时间归档。需对照长文验证 desc 是否截断。
- [图片](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/source/application/image.py) 遍历 imageList，从默认或预览字段构造候选地址。地址和文件扩展名无法证明原图或无水印。需用自有原件对照分辨率、画面和文件内容，分别记录结果。
- [视频](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/source/application/video.py) 优先尝试原始视频字段，回退时按高度、码率或大小选流。三个指标可能选出不同文件，需记录实际画质。

### 复用和分发

[微博项目目录](https://github.com/dataabc/weibo-crawler/tree/110cdba65f7e8085f181d88b43cb917bcd388a87) 与 README 未见明确代码许可证。按 [GitHub 说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)，不默认允许复制、改编和分发。

[XHS 项目 LICENSE](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/LICENSE) 为 GPLv3。按第 4–6 条，分发受覆盖代码需保留声明和许可证，分发修改版还需注明修改及日期、按 GPLv3 授权受覆盖的整部作品，分发二进制时按规定提供对应源码。README 另有再授权、专利和宣传声明，与许可条款的关系需在复用前澄清。建议两项目均只参考行为，独立实现。第三方依赖和内容权利另核。
