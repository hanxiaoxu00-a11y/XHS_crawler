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

## 1.2 接口和登录限制

上述 README 称 Cookie 可选，但未配置时视频可能只有低清。其功能清单列有浏览器读取 Cookie，详细说明却标为失效，不能将自动读取作为前提。视频画质说明不代表账号主页免登录。遇登录失效、验证码或访问限制时暂停。

[账号模块](https://github.com/JoeanAmier/XHS-Downloader/blob/798efad312117471105b017c96b8010f3bc0ddc7/source/application/user_posted.py) 有请求方法，但该版本 run 方法仅为占位。README 的批量方案依赖用户脚本提取链接。现有证据不能证明只给账号 ID 就能自动翻完历史，也不能推断平台完全不支持。TODO 1.2 其余 15 项均未实测。

## 1.3 初步技术结论

| 判断 | 范围与风险 |
|---|---|
| 有实现参考 | 链接输入、标题正文分离、作者和时间字段、按序处理媒体。真实字段完整性待验。 |
| 有条件 | 视频质量、图片原始程度受实际可访问资源影响。禁止以请求成功替代质量校验。 |
| 目前无法承诺 | 全部历史作品、每张无水印原图及所有视频最高画质。暂无足够依据判定某项绝对不可实现。 |

建议先用获授权的长文、多图和视频样本核对正文换行、媒体数量顺序及质量。链接 MVP 按笔记 ID 去重，正文先保存，媒体逐个记状态，单项失败只补缺失项。账号入口单独用已知作品清单核对跨页、置顶、重复、末页及中断恢复。无法确认末页时报告扫描不完整。以上均为建议，未变更 PRD，实测后再更新本报告。

## Phase 1 样本复核

以下实测补充前述静态分析，结论仅适用于访问时可见内容。

- 第 6 条的 desc 长度为 0，页面正文元素文本长度也为 0，标题独立显示。未发现漏采，需区分空正文和缺少字段。
- 第 3 条 4 张 WebP 预览未见明显新增平台水印。第 4 张两个公开候选均为 1080×2390，低于元数据 1220×2700。现有路径不能保证无水印原图，同尺寸也不能证明原始文件一致。
- 第 1 条所列可用视频流最高 720p，与本地解码 1280×720 一致。
- 复用项目专用 Chrome 后可见个人入口。新建不持久化的独立上下文，仅在内存传递本站 Cookie，再次访问同站时个人入口身份一致。未记录身份和凭据。该结果不保证长期有效。
- 样本主页返回 24 个不同作品 ID，包括已知 22 条及可见置顶项。滚动到底后作品列表 hasMore 为 false，游标为空。单页样本无法证明多页完整性。

### 跨页对照

第二个公开主页通过正常滚动加载，首次观察到 62 条记录，之后 11 次增长到 367 条。按笔记 ID 去重后为 365 篇，2 条可见置顶均在列表内。新一页加载后，前一页的 ID 集合均保留。末次 hasMore 为 false 且游标为空。给定 62 条分享链接去重后的 61 篇全部在主页中（图文 45，视频 16）。仅说明本次可见列表已到末页，不推断已隐藏、删除或平台未展示的作品。
