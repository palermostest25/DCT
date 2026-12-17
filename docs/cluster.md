# Clusters

DCT works on standalone nodes and on clusters of any name or size. Nothing cluster-specific is stored in this project.

- **Install on every node**, one node at a time, before creating DCTs (an upstream requirement: all nodes must reserve the same guest IDs).
- **Updates**: use each node's Updates window. Upgrade nodes one at a time; wait until a node is back (web interface reachable, `dct-distribution doctor` clean) before the next. Keep quorum: never take more nodes down than your cluster tolerates.
- **Versions**: `dct-distribution status` shows a node's distribution, version and channel. Keep all nodes on the same channel and version; migration, replication and HA require compatible nodes (upstream rule).
- **Switching** changes only the node you select. The panel says how many nodes the cluster has. Switch the others the same way.
- **Runtimes**: microVM support is per node (`dct-microvm status`). Only migrate a microVM DCT to nodes where the runtime is available, or it will refuse to start there.
- **HA**: upstream's HA limitations apply unchanged (quorum, a complete replica on an eligible node).

DCT never upgrades, switches or reboots several nodes at once.
