# RK3568 文件服务器备份说明

备份日期：2026-10-12
开发板：RK3568（192.168.18.71，root / xxxx）

## 备份内容

| 文件 | 对应开发板位置 | 用途 |
|---|---|---|
| file_server.py | /userdata/app/file_server.py | 文件服务器核心程序（80 端口，上传/下载/删除/列表） |
| S99fileserver | /etc/init.d/S99fileserver | 开机自启脚本（需 755 权限） |
| nginx.conf | /etc/nginx/nginx.conf | nginx 配置：监听 8080，网页根目录 /userdata/www |
| index.html | /userdata/www/index.html | 网页首页（测试页） |

## 恢复步骤（在新板/重刷系统后）

1. 上传 4 个文件到对应位置：
   - `file_server.py` → `/userdata/app/file_server.py`
   - `S99fileserver` → `/etc/init.d/S99fileserver`
   - `nginx.conf` → `/etc/nginx/nginx.conf`
   - `index.html` → `/userdata/www/index.html`
2. 设置权限：
   ```
   chmod 755 /userdata/app/file_server.py /etc/init.d/S99fileserver
   chmod 644 /userdata/www/index.html
   ```
3. 启动服务：
   ```
   /etc/init.d/S99fileserver start   # 启动文件服务器（80 端口）
   /etc/init.d/S50nginx start        # 启动 nginx（8080 端口，如未运行）
   ```
   或直接重启开发板，两个服务会自动启动。

## 访问地址

- 文件管理器（上传/下载/删除）：http://192.168.18.71/
- nginx 静态网页：http://192.168.18.71:8080/
- SSH：ssh root@192.168.18.71（密码 xxxx）

> **注意：IP 是板端静态配置，不会随网络环境自动变化**
>
> `192.168.18.71` 写死在开发板 `/etc/init.d/S99myinit` 中（静态配置，非 DHCP 分配）：
>
> ```sh
> /sbin/ifconfig eth0 192.168.18.71 netmask 255.255.255.0 up
> /sbin/route add default gw 192.168.18.1 dev eth0
> ```
>
> - 换路由器 / 换网段后，开发板**仍保持这个 IP**。若新网段不是 `192.168.18.x`，板子将无法访问，上面的地址也就失效了。
> - 换网络的办法：通过**串口终端**登录开发板，把 `/etc/init.d/S99myinit` 里的 IP 和网关改成新网段的值，重启生效；或者把新路由器的 LAN 网段改回 `192.168.18.x`。
> - 文件服务器与 nginx 都监听所有网卡（0.0.0.0），IP 变更后**服务本身无需改任何配置**，用新 IP 访问即可。

## 注意

- 上传到 /userdata/www 的用户文件不在本备份内，如需备份请单独打包该目录
- 网页删除功能会直接删除文件且不可恢复，删除 index.html 会使首页 404（重新上传即可）
