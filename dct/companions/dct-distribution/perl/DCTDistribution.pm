package PVE::API2::DCTDistribution;

# DCT distribution panel API: /nodes/{node}/docker/distribution
# Shipped by the dct-distribution package and mounted by the enhanced build of
# Dockers for PVE. Every call runs one fixed dct-distribution subcommand; no
# request value reaches a shell.

use strict;
use warnings;
use base qw(PVE::RESTHandler);
use JSON qw(decode_json);
use PVE::JSONSchema qw(get_standard_option);
use PVE::RPCEnvironment;
use PVE::Tools;

my $cli = '/usr/sbin/dct-distribution';

sub json_command {
    my (@args) = @_;
    my $text = '';
    my $error = '';
    eval {
        PVE::Tools::run_command([$cli, @args], timeout => 900,
            outfunc => sub { $text .= "$_[0]\n"; }, errfunc => sub { $error .= "$_[0]\n"; });
    };
    die(($error || $@) . "\n") if $@;
    return decode_json($text);
}

sub target {
    my ($value) = @_;
    # Request values are tainted under perl -T; only fixed values continue.
    die "Invalid target\n" unless defined($value) && $value =~ /\A(original|enhanced)\z/;
    return $1;
}

__PACKAGE__->register_method({
    name => 'status',
    path => '',
    method => 'GET',
    protected => 1,
    proxyto => 'node',
    description => 'DCT distribution, versions, update channel, compatibility and runtime integrations of this node.',
    permissions => { check => ['perm', '/nodes/{node}', ['Sys.Audit']] },
    parameters => { additionalProperties => 0, properties => { node => get_standard_option('pve-node') } },
    returns => { type => 'object' },
    code => sub { return json_command('status', '--json'); },
});

__PACKAGE__->register_method({
    name => 'plan',
    path => 'plan',
    method => 'GET',
    protected => 1,
    proxyto => 'node',
    description => 'Explain a distribution switch without changing anything.',
    permissions => { check => ['perm', '/nodes/{node}', ['Sys.Modify']] },
    parameters => { additionalProperties => 0, properties => {
        node => get_standard_option('pve-node'),
        target => { type => 'string', enum => ['original', 'enhanced'] },
    } },
    returns => { type => 'object' },
    code => sub {
        my ($param) = @_;
        return json_command('plan', target($param->{target}), '--json');
    },
});

__PACKAGE__->register_method({
    name => 'switch',
    path => 'switch',
    method => 'POST',
    protected => 1,
    proxyto => 'node',
    description => 'Switch this node to the reviewed distribution plan. Runs as a task.',
    permissions => { check => ['perm', '/nodes/{node}', ['Sys.Modify']] },
    parameters => { additionalProperties => 0, properties => {
        node => get_standard_option('pve-node'),
        target => { type => 'string', enum => ['original', 'enhanced'] },
        plan => { type => 'string', pattern => '[0-9a-f]{64}', description => 'plan_id of the reviewed plan.' },
    } },
    returns => { type => 'string' },
    code => sub {
        my ($param) = @_;
        my $rpc = PVE::RPCEnvironment::get();
        my $user = $rpc->get_user();
        my $goal = target($param->{target});
        die "Invalid plan\n" unless $param->{plan} =~ /\A([0-9a-f]{64})\z/;
        my $plan = $1;
        die "Invalid user\n" unless $user =~ /\A([^\s\/]+)\z/;
        my $request_user = $1;
        return $rpc->fork_worker('dctswitch', $goal, $user, sub {
            # Run in its own unit so reloading the PVE services cannot interrupt the package transaction.
            PVE::Tools::run_command(['systemd-run', '--quiet', '--wait', '--pipe', '--collect',
                '--unit=dct-distribution-switch', "--setenv=DCT_REQUEST_USER=$request_user",
                $cli, 'switch', $goal, '--yes', "--plan=$plan"]);
        });
    },
});

1;
