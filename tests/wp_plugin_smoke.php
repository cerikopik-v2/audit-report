<?php
/**
 * Standalone smoke test for wordpress/briz-audit-report/briz-audit-report.php.
 * Verifies clean loading (including double-include), PHP 7.4-8.5 strict error/deprecation
 * compliance, settings sanitization, shortcode rendering, and REST handler edge cases.
 */

error_reporting(E_ALL);
set_error_handler(function ($severity, $message, $file, $line) {
    throw new ErrorException($message, 0, $severity, $file, $line);
});

if (!defined('ABSPATH')) {
    define('ABSPATH', __DIR__ . '/');
}

$GLOBALS['__wp_actions']      = [];
$GLOBALS['__wp_shortcodes']   = [];
$GLOBALS['__wp_rest_routes']  = [];
$GLOBALS['__wp_options']      = [];
$GLOBALS['__wp_transients']   = [];
$GLOBALS['__wp_logged_in']    = false;
$GLOBALS['__wp_permalink']    = false;
$GLOBALS['__wp_enqueued_css'] = [];
$GLOBALS['__wp_enqueued_js']  = [];
$GLOBALS['__wp_current_user'] = null;

if (!class_exists('WP_Error')) {
    class WP_Error {
        public $code;
        public $message;
        public $data;

        public function __construct($code = '', $message = '', $data = '') {
            $this->code    = $code;
            $this->message = $message;
            $this->data    = $data;
        }

        public function get_error_code() {
            return $this->code;
        }

        public function get_error_message() {
            return $this->message;
        }
    }
}

if (!class_exists('WP_User')) {
    class WP_User {
        public $ID = 1;
        public $display_name = 'Тестов Тест';
        public $user_login = 'testov';
        public $user_email = 'testov@burservis.ru';
    }
}

if (!class_exists('WP_REST_Request')) {
    class WP_REST_Request {
        private $json_params = [];
        private $params = [];

        public function __construct($json_params = [], $params = []) {
            $this->json_params = $json_params;
            $this->params      = $params;
        }

        public function get_json_params() {
            return $this->json_params;
        }

        public function get_params() {
            return $this->params;
        }
    }
}

function plugin_dir_url($file) {
    return 'https://life.burservis.ru/wp-content/plugins/briz-audit-report/';
}

function add_action($tag, $callback) {
    $GLOBALS['__wp_actions'][$tag][] = $callback;
}

function add_shortcode($tag, $callback) {
    $GLOBALS['__wp_shortcodes'][$tag] = $callback;
}

function get_option($option, $default = false) {
    return isset($GLOBALS['__wp_options'][$option]) ? $GLOBALS['__wp_options'][$option] : $default;
}

function wp_parse_args($args, $defaults = []) {
    if (!is_array($args)) {
        $args = [];
    }
    return array_merge($defaults, $args);
}

function add_options_page($page_title, $menu_title, $capability, $menu_slug, $callback) {}
function register_setting($option_group, $option_name, $args = []) {}

function sanitize_text_field($str) {
    return is_scalar($str) ? trim(strip_tags((string) $str)) : '';
}

function sanitize_file_name($filename) {
    if (!is_scalar($filename)) {
        return '';
    }
    return preg_replace('/[^A-Za-z0-9._-]/', '', (string) $filename);
}

function sanitize_email($email) {
    return is_scalar($email) ? trim((string) filter_var((string) $email, FILTER_SANITIZE_EMAIL)) : '';
}

function is_email($email) {
    return is_string($email) && false !== filter_var($email, FILTER_VALIDATE_EMAIL);
}

function current_user_can($cap) {
    return true;
}

function is_user_logged_in() {
    return (bool) $GLOBALS['__wp_logged_in'];
}

function wp_get_current_user() {
    if (null === $GLOBALS['__wp_current_user']) {
        $GLOBALS['__wp_current_user'] = new WP_User();
    }
    return $GLOBALS['__wp_current_user'];
}

function esc_url_raw($url) {
    return (string) $url;
}

function esc_url($url) {
    return htmlspecialchars((string) $url, ENT_QUOTES, 'UTF-8');
}

function esc_attr($text) {
    return htmlspecialchars((string) $text, ENT_QUOTES, 'UTF-8');
}

function esc_html($text) {
    return htmlspecialchars((string) $text, ENT_QUOTES, 'UTF-8');
}

function rest_url($path = '') {
    return 'https://life.burservis.ru/wp-json/' . ltrim((string) $path, '/');
}

function wp_create_nonce($action = -1) {
    return 'test_nonce_123';
}

function settings_fields($option_group) {}
function submit_button($text = 'Save') {}

function wp_json_encode($data) {
    return json_encode($data, JSON_UNESCAPED_UNICODE);
}

function wp_register_style($handle, $src, $deps = [], $ver = false) {}
function wp_register_script($handle, $src, $deps = [], $ver = false, $in_footer = false) {}

function wp_enqueue_style($handle) {
    $GLOBALS['__wp_enqueued_css'][] = $handle;
}

function wp_enqueue_script($handle) {
    $GLOBALS['__wp_enqueued_js'][] = $handle;
}

function wp_localize_script($handle, $object_name, $l10n) {}

function wp_login_url($redirect = '') {
    return 'https://life.burservis.ru/wp-login.php?redirect_to=' . urlencode((string) $redirect);
}

function get_permalink() {
    return $GLOBALS['__wp_permalink'];
}

function register_rest_route($namespace, $route, $args = []) {
    $GLOBALS['__wp_rest_routes'][] = $namespace . $route;
}

function is_wp_error($thing) {
    return $thing instanceof WP_Error;
}

function rest_ensure_response($response) {
    return $response;
}

function wp_remote_get($url, $args = []) {
    return new WP_Error('mocked', 'Mocked network');
}

function wp_remote_post($url, $args = []) {
    return new WP_Error('mocked', 'Mocked network');
}

function wp_remote_retrieve_response_code($resp) {
    return 0;
}

function wp_remote_retrieve_body($resp) {
    return '';
}

function get_transient($transient) {
    return isset($GLOBALS['__wp_transients'][$transient]) ? $GLOBALS['__wp_transients'][$transient] : false;
}

function set_transient($transient, $value, $expiration = 0) {
    $GLOBALS['__wp_transients'][$transient] = $value;
    return true;
}

$plugin_file = __DIR__ . '/../wordpress/briz-audit-report/briz-audit-report.php';
// Load twice to verify guard against duplicate include / fatal redeclaration.
require $plugin_file;
require $plugin_file;

if (!isset($GLOBALS['__wp_actions']['plugins_loaded']) || empty($GLOBALS['__wp_actions']['plugins_loaded'])) {
    fwrite(STDERR, "plugins_loaded hook was not registered\n");
    exit(1);
}

foreach ($GLOBALS['__wp_actions']['plugins_loaded'] as $cb) {
    call_user_func($cb);
}

$plugin = Briz_Audit_Report_Plugin::instance();
$plugin->register_settings_page();
$plugin->register_settings();
$plugin->register_assets();
$plugin->register_rest_routes();

// Test sanitize_settings with valid, empty, and hostile non-string inputs.
$clean_valid = $plugin->sanitize_settings([
    'github_repo'      => 'cerikopik-v2/audit-report/',
    'github_branch'    => 'main',
    'github_workflow'  => 'generate-report.yml',
    'github_token'     => 'github_pat_dummy',
    'allowed_domains'  => 'BurServis.ru, burworld.ru',
    'cooldown_seconds' => '30',
]);
if ('cerikopik-v2/audit-report' !== $clean_valid['github_repo'] || 30 !== $clean_valid['cooldown_seconds']) {
    fwrite(STDERR, "sanitize_settings valid input mismatch\n");
    exit(1);
}

$clean_hostile = $plugin->sanitize_settings([
    'github_repo'      => ['nested' => 'bad'],
    'github_branch'    => null,
    'github_workflow'  => 123,
    'github_token'     => ['bad'],
    'allowed_domains'  => ['bad'],
    'cooldown_seconds' => ['bad'],
]);
if ('cerikopik-v2/audit-report' !== $clean_hostile['github_repo'] || 15 !== $clean_hostile['cooldown_seconds']) {
    fwrite(STDERR, "sanitize_settings hostile input mismatch\n");
    exit(1);
}

// Render settings page cleanly.
ob_start();
$plugin->render_settings_page();
$settings_html = ob_get_clean();
if (false === strpos($settings_html, 'briz-test-github')) {
    fwrite(STDERR, "render_settings_page output missing expected button\n");
    exit(1);
}

// Render shortcode logged out with get_permalink() === false (PHP 8.5 safety).
$GLOBALS['__wp_logged_in']    = false;
$GLOBALS['__wp_permalink']    = false;
$GLOBALS['__wp_enqueued_css'] = [];
$logged_out_html              = $plugin->render_shortcode();
if (false === strpos($logged_out_html, 'briz-report-auth-notice') || !in_array('briz-audit-report-form', $GLOBALS['__wp_enqueued_css'], true)) {
    fwrite(STDERR, "render_shortcode logged-out output or CSS enqueue mismatch\n");
    exit(1);
}

// Render shortcode logged in.
$GLOBALS['__wp_logged_in'] = true;
$GLOBALS['__wp_permalink'] = 'https://life.burservis.ru/briz-report/';
$logged_in_html            = $plugin->render_shortcode();
if (false === strpos($logged_in_html, 'data-briz-report-form') || false === strpos($logged_in_html, 'testov@burservis.ru')) {
    fwrite(STDERR, "render_shortcode logged-in output mismatch\n");
    exit(1);
}

// REST handlers without token should return WP_Error cleanly.
$test_res = $plugin->handle_test_connection();
if (!is_wp_error($test_res) || 'missing_token' !== $test_res->get_error_code()) {
    fwrite(STDERR, "handle_test_connection missing_token mismatch\n");
    exit(1);
}

$req_res = $plugin->handle_report_request(new WP_REST_Request(['entity_type' => 'audits', 'record_number' => '3934']));
if (!is_wp_error($req_res) || 'plugin_not_configured' !== $req_res->get_error_code()) {
    fwrite(STDERR, "handle_report_request plugin_not_configured mismatch\n");
    exit(1);
}

// REST validation with configured token and hostile params.
$GLOBALS['__wp_options']['briz_audit_report_settings'] = ['github_token' => 'github_pat_dummy'];
$bad_req = $plugin->handle_report_request(new WP_REST_Request(['entity_type' => ['bad'], 'record_number' => ['bad']]));
if (!is_wp_error($bad_req) || 'invalid_type' !== $bad_req->get_error_code()) {
    fwrite(STDERR, "handle_report_request hostile params validation mismatch\n");
    exit(1);
}

echo 'OK: WP plugin smoke test passed on PHP ' . PHP_VERSION . PHP_EOL;
