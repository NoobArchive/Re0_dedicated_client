<p align="center">
  <a href="https://fsj.mqgamer.com">
    <picture>
      <img src="overlay/lua/etc/logo0.jpg" alt="re0 logo">
    </picture>
  </a>
</p>
<p align="center">Re:ZERO -Starting Rhythm Painters in Another Client Patch-</p>

# Re: 从零开始的粉刷匠大作战异世界客户端补丁

很遗憾，事与愿违，我们需要制作专门的粉刷匠包体来暂时让一切恢复运转。

re0hook Hook 和 Lua 更改

## Native - ShellClient

`libShellClient.so` 已修补且自动加载 `libre0hook.so`。

曾经我们以为只需要几个 NOP 补丁，后续发现补丁复杂度猛烈增加，包括一些代码洞也被占用，我们不可能永远找 cave，决定自行开发注入库。

- 客户端继续处理在线模式圈地逻辑
- 延迟上限触发断线重连窗口阈值提高
- <未写完，待填>

## Native - Re0Hook

`libre0hook.so`

- 重连进场轨迹线同步 - re0_line_sync();
- <未写完，待填>
