// DCT: distribution panel. Shows which distribution of Dockers for PVE this node runs
// and offers a reviewed switch to the original upstream packages. The API comes from
// the optional dct-distribution package; without it the panel explains how to add it.
Ext.define('PVE.betterdocker.Distribution', {
    extend: 'Ext.panel.Panel', alias: 'widget.pveDctDistribution', scrollable: true, bodyPadding: 10,
    initComponent: function () {
        const me = this;
        const node = me.pveSelNode.data.node;
        const base = '/nodes/' + encodeURIComponent(node) + '/docker/distribution';
        const grid = Ext.create('Ext.grid.Panel', {
            hideHeaders: true, disableSelection: true, border: false,
            store: { fields: ['key', 'value'], data: [] },
            columns: [{ dataIndex: 'key', width: 230, renderer: value => Ext.htmlEncode(translate(value)) },
                { dataIndex: 'value', flex: 1, renderer: Ext.htmlEncode }],
        });
        const intro = Ext.create('Ext.Component', { padding: '0 0 10 0', html: Ext.htmlEncode(translate(
            'DCT is an independently maintained distribution of Dockers for PVE that follows the original project and ' +
            'updates through the Proxmox VE Updates window. You can return to the original, unmodified packages at any time.')) });
        const switchButton = Ext.create('Ext.button.Button', {
            text: translate('Switch to Original DCT'), iconCls: 'fa fa-exchange', disabled: true,
            handler: () => me.review('original'),
        });
        const describeRuntimes = items => items.length ? items.map(item => item.name + ' ' + item.version + ' — ' +
            (item.available ? translate('available') : translate('unavailable') + (item.detail ? ': ' + item.detail : ''))).join('; ') :
            translate('Standard Docker only');
        me.reload = () => request({ url: base, method: 'GET',
            failure: response => {
                if (me.destroyed) { return; }
                switchButton.setDisabled(true);
                const missing = response.status === 501 || response.status === 404;
                Proxmox.Utils.setErrorMask(grid, missing ? Ext.htmlEncode(translate(
                    'The dct-distribution package is not installed on this node. Run: apt install dct-distribution')) : response.htmlStatus);
            },
            success: response => {
                if (me.destroyed) { return; }
                Proxmox.Utils.setErrorMask(grid, false);
                const info = response.result.data;
                const compatibility = info.compatibility || {};
                const distribution = { enhanced: 'Enhanced DCT', experimental: 'Enhanced DCT (experimental build)',
                    original: 'Original Dockers for PVE', script: 'Original Dockers for PVE (script installation)' }[info.distribution] || info.distribution;
                grid.getStore().loadData([
                    { key: 'Distribution', value: translate(distribution) },
                    { key: 'Installed version', value: info.installed || '—' },
                    { key: 'Upstream version', value: info.upstream_version || '—' },
                    { key: 'Update channel', value: translate(info.channel_label || '') },
                    { key: 'Latest available', value: (info.candidate || '—') + (info.update_available ? ' — ' + translate('update available in Updates') : '') },
                    { key: 'Proxmox VE compatibility', value: (compatibility.status || 'unknown') + (compatibility.pve ? ' — ' + compatibility.pve : '') +
                        (compatibility.integration ? ', ' + translate('integration') + ' ' + compatibility.integration : '') },
                    { key: 'Supported Proxmox VE', value: compatibility.supported || '—' },
                    { key: 'Runtime integrations', value: describeRuntimes(info.runtimes || []) },
                    { key: 'Cluster', value: (info.cluster_nodes || []).length > 1 ? translate('This panel manages node') + ' ' + info.node +
                        ' ' + translate('only') + ' (' + info.cluster_nodes.length + ' ' + translate('nodes') + ')' : translate('Standalone node') },
                ]);
                switchButton.setDisabled(!['enhanced', 'experimental'].includes(info.distribution));
            } });
        me.review = target => {
            me.mask(translate('Checking the') + ' ' + target + ' ' + translate('channel…'));
            request({ url: base + '/plan', method: 'GET', params: { target }, timeout: 600000,
                callback: () => { if (!me.destroyed) { me.unmask(); } },
                success: response => me.confirm(target, response.result.data) });
        };
        me.confirm = (target, plan) => {
            const list = (title, items, icon) => items.length ? '<p><b>' + Ext.htmlEncode(translate(title)) + '</b></p><ul>' +
                items.map(item => '<li>' + (icon ? '<i class="fa ' + icon + '"></i> ' : '') + Ext.htmlEncode(item) + '</li>').join('') + '</ul>' : '';
            const html = '<p>' + Ext.htmlEncode(translate('Switch this node to the original, unmodified Dockers for PVE packages, ' +
                'delivered through the Original channel of the DCT repository so Proxmox updates keep working. ' +
                'The DCT repository is not an official upstream repository.')) + '</p>' +
                '<p>' + Ext.htmlEncode((plan.current || '?') + ' → ' + (plan.version || '?')) + '</p>' +
                list('Blocked', plan.blockers, 'fa-times critical') + list('What will happen', plan.actions) +
                list('Notes', plan.notes) + '<p>' + Ext.htmlEncode(plan.scope) + '</p>' +
                '<p>' + Ext.htmlEncode(translate('To leave DCT completely, see "Return to upstream" in the DCT documentation.')) + '</p>';
            const confirmBox = Ext.create('Ext.form.field.Checkbox', { boxLabel: translate('I reviewed this plan'), hidden: !plan.ready });
            const win = Ext.create('Ext.window.Window', {
                title: translate('Switch to Original DCT') + ' — ' + node, modal: true, width: 640, maxHeight: 640, scrollable: true, bodyPadding: 12,
                items: [{ xtype: 'component', html }, confirmBox],
                buttons: [{ text: translate('Cancel'), handler: () => win.close() }, {
                    text: translate('Switch'), disabled: true, itemId: 'go', cls: 'critical',
                    handler: () => request({ url: base + '/switch', method: 'POST', params: { target, plan: plan.plan_id },
                        success: response => {
                            win.close();
                            const viewer = task(response);
                            viewer.on('destroy', () => { Ext.Msg.alert(translate('Switch finished'),
                                translate('Reload the page (Ctrl+Shift+R) to load the interface of the installed distribution.')); me.reload(); });
                        } }),
                }],
            });
            confirmBox.on('change', (box, value) => win.down('#go').setDisabled(!value || !plan.ready));
            win.show();
        };
        me.items = [intro, grid];
        me.tbar = [{ text: translate('Refresh'), handler: () => me.reload() }, '-', switchButton];
        me.callParent(); me.on('activate', () => me.reload()); me.on('afterrender', () => me.reload(), me, { single: true });
    },
});
// An ExtJS class override keeps the native and Docker node items: callParent runs them first.
Ext.define('PVE.betterdocker.DistributionNodeIntegration', {
    override: 'PVE.node.Config',
    initComponent: function () {
        this.callParent(arguments);
        this.insertNodes([{ xtype: 'pveDctDistribution', title: 'DCT', itemId: 'dctdistribution',
            iconCls: 'fa fa-cubes', pveSelNode: this.pveSelNode }]);
    },
});
