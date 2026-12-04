# 服务器部署说明

项目已内置训练好的模型和演示数据，服务器上主要做三步：上传、安装依赖、启动。

## 一、Linux 服务器（推荐）

1. 使用 FinalShell 或其他 SFTP 工具，把整个项目文件夹上传到服务器，例如放到 `/home/lingxi`。
2. 进入目录并安装依赖：

   ```bash
   cd /home/lingxi
   bash install_server.sh
   ```

脚本会自动创建虚拟环境并安装 CPU 版 PyTorch，不会下载几个 GB 的 CUDA 显卡依赖。

如提示缺少 `venv`，先执行：

```bash
sudo apt install -y python3-venv python3-pip
```

3. 启动服务：

   ```bash
   bash start_server.sh
   ```

4. 看到 `Uvicorn running on http://0.0.0.0:8000` 后，从你自己的电脑访问：

   ```text
   http://服务器公网IP:8000
   ```

如果希望关闭 FinalShell 后服务继续运行，使用后台模式：

```bash
nohup python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &
```

查看日志：`tail -f server.log`；停止服务：`pkill -f uvicorn`。

如网络安装依赖较慢，可换国内镜像：

```bash
python3 -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## 二、Windows 服务器

1. 使用 FinalShell 或其他 SFTP 工具，把整个项目文件夹上传到服务器，例如放到 `C:\lingxi`。
2. 上传后确认目录里有 `app`、`scripts`、`requirements.txt`、`start_server.bat`。

3. 双击 `install_server.bat` 安装依赖。
4. 双击 `start_server.bat` 启动服务。
5. 看到 `Uvicorn running on http://0.0.0.0:8000` 后：
   - 服务器本机访问：`http://127.0.0.1:8000`
   - 外部访问：`http://服务器公网IP:8000`

注意：不要在浏览器里访问 `0.0.0.0`。

## 三、防火墙与安全组

- Linux（云服务器）：

  ```bash
  sudo ufw allow 8000/tcp
  ```

  如果使用阿里云、腾讯云，还需要在控制台“安全组”中添加“入方向”，放行 TCP 8000。

- Windows：管理员运行
  ```bat
  netsh advfirewall firewall add rule name="Allow8000" dir=in action=allow protocol=TCP localport=8000
  ```

## 四、演示账号

- 客户：`customer1` / `123456`
- 客服：`agent1` / `123456`
- 密保问题：`我的宠物名字是？`，答案：`小花`

## 五、长期运行建议

普通命令行窗口关闭后服务会停止。Linux 建议使用 nohup、screen、tmux 或 Supervisor 托管进程。

需要重置演示数据或重新训练时执行：

```bash
bash refresh_data.sh
```
