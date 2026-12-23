# M7 历史脚本

这两个脚本用于 M7F 阶段的历史验证和运维工作，现归档于 `scripts/legacy/`，供维护者查阅；它们不属于当前日常运行入口。

- `m7f_formal_driver.py`：M7F 历史正式流程驱动脚本；原位置为仓库根目录 `/_m7f_formal_driver.py`，现位置为 `scripts/legacy/m7f_formal_driver.py`。未经单独确认，不要运行。
- `m7f_pointer_switch.py`：M7F 历史生产指针切换工具；原位置为仓库根目录 `/_m7f_pointer_switch.py`，现位置为 `scripts/legacy/m7f_pointer_switch.py`。该脚本涉及生产指针切换，未经 Owner 明确授权，严禁执行。

迁移原因：将历史脚本从仓库根目录归入 legacy 目录，明确其历史用途并避免与当前入口混淆。迁移仅移动文件，未修改脚本内容或业务逻辑。
