# Lavik Embedded 0.6.0 与四款存储引擎的 1 TiB 实测

2026 年 12 月 17–18 日，在一台 Azure Standard_L32aos_v5 上测试 Lavik 的同步和异步接口，以及 RocksDB、LevelDB、LMDB、WiredTiger 的同步单键接口。Lavik 由[提交 48ea695](https://github.com/eloqdata/lavik/commit/48ea695e59e8febf36d11f95eb4a30ae50798a7a) 的源码树编译，使用 Release 配置。

[汇总 CSV](summary.csv) · [全部计时窗口](windows.csv) · [内存采样](memory-samples.csv) · [测试源码](source/) · [原始输出](raw/) · [复现指南](REPRODUCE.md) · [采样与校验方法](METHODOLOGY.md)

## 吞吐

单位为万次操作/秒。各列分别取三轮正式测量的中位数。混合负载统计读取和更新的总次数。

| 引擎与接口 | 纯随机读 | 95% 读、5% 随机更新 | 纯随机覆盖写 |
|---|---:|---:|---:|
| Lavik 异步 | 343.65 | 305.45 | 218.99 |
| Lavik 同步 | 210.77 | 200.82 | 211.27 |
| RocksDB Direct | 182.06 | 105.78 | 32.34 |
| RocksDB 缓冲 | 63.39 | 30.75 | 33.35 |
| WiredTiger | 64.12 | 61.44 | 6.79 |
| LevelDB | 54.88 | 26.57 | 1.18 |
| LMDB | 58.62 | 23.05 | 0.86 |

## 测试范围

每个库有 1,073,741,824 个 16 字节键，每个值 1,024 字节。1 TiB 只计值。关闭压缩，均匀随机取键，更新只覆盖已有记录。每组预热 90 秒，再测 3 个 60 秒窗口，计入最后一批请求的等待时间。CPU 为进程 CPU 秒数除以实际秒数，包含前台和后台线程。峰值内存包含计入服务的文件页缓存，Lavik 另计 8 GiB 显式大页。

- AMD EPYC 9V45，16 个物理核、32 个逻辑 CPU，251.7 GiB 可用物理内存，两块 10.5 TiB 本地 NVMe。Ubuntu 24.04.5 LTS，Linux 7.0.0-1020-azure。各组依次独占机器，无额外进程内存上限。
- Lavik 通过 SPDK 直接访问双盘。其他引擎使用 ext4 和双盘 RAID 0。各组选用不同的并发度。结果只适用于这里的配置与负载，不涵盖有序范围扫描、批量导入或断电恢复。
- 写延迟计至单键调用成功返回。RocksDB 与 LevelDB 开启 WAL、关闭逐笔同步。LMDB 使用 MDB_NOSYNC。WiredTiger 开启日志并关闭逐事务同步。Lavik 等待 SET 返回 OK。各组持久性保证有差异。
- [同步选参](sync-scan.csv)、[覆盖写选参](write-scan.csv)和[重开核对记录](write-checks.csv)单独保存。RocksDB 覆盖写使用调优后的配置，[原配置结果](raw/write/peers/stock-summary.csv)也保留在仓库中。

## 图表

![随机读吞吐、P99、CPU 和峰值内存](figure-1.png)

![混合负载吞吐、读写 P99、CPU 和峰值内存](figure-2.png)

![随机覆盖写吞吐、P99、CPU 和峰值内存](figure-3.png)

## 离线核对

在本目录运行 `python3 verify.py`。只依赖 Python 3 标准库，无需云主机或数据库。脚本检查 [SHA-256 清单](SHA256SUMS)，从原始程序输出核对 84 个窗口、21 组汇总、峰值内存和 7 组覆盖写的抽样校验计数。部分引擎将诊断信息写到 CSV 标准输出中，脚本按表头和引擎标识筛选数据行。

归档只包含测量数据、测试程序、配置与记录，不包含库文件或抽样键值清单。已省略主机名和 RAID UUID，并把日志中的用户主目录缩写为 `~`。
