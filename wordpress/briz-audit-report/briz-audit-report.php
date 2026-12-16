<?php
/**
 * Plugin Name:       БРИЗ — Генератор PDF-отчётов
 * Description:       Форма заказа корпоративных PDF-отчётов по аудитам и инструментам для руководителей из БРИЗ через GitHub Actions с отправкой на корпоративную почту.
 * Version:           1.0.1
 * Author:            БурСервис
 * Requires at least: 5.8
 * Requires PHP:      7.4
 * Text Domain:       briz-audit-report
 */

defined('ABSPATH') || exit;

if (!defined('BRIZ_AUDIT_REPORT_VERSION')) {
    define('BRIZ_AUDIT_REPORT_VERSION', '1.0.1');
}
if (!defined('BRIZ_AUDIT_REPORT_OPTION')) {
    define('BRIZ_AUDIT_REPORT_OPTION', 'briz_audit_report_settings');
}
if (!defined('BRIZ_AUDIT_REPORT_URL')) {
    define('BRIZ_AUDIT_REPORT_URL', plugin_dir_url(__FILE__));
}

if (!class_exists('Briz_Audit_Report_Plugin', false)) {

final class Briz_Audit_Report_Plugin {

    private static $instance = null;

    public static function instance() {
        if (null === self::$instance) {
            self::$instance = new self();
        }
        return self::$instance;
    }

    private function __construct() {
        add_action('admin_menu', [$this, 'register_settings_page']);
        add_action('admin_init', [$this, 'register_settings']);
        add_action('rest_api_init', [$this, 'register_rest_routes']);
        add_action('wp_enqueue_scripts', [$this, 'register_assets']);
        add_shortcode('briz_audit_report', [$this, 'render_shortcode']);
    }

    public function get_defaults() {
        return [
            'github_repo'      => 'cerikopik-v2/audit-report',
            'github_branch'    => 'main',
            'github_workflow'  => 'generate-report.yml',
            'github_token'     => '',
            'allowed_domains'  => '',
            'cooldown_seconds' => 15,
        ];
    }

    public function get_settings() {
        $saved = get_option(BRIZ_AUDIT_REPORT_OPTION, []);
        if (!is_array($saved)) {
            $saved = [];
        }
        return wp_parse_args($saved, $this->get_defaults());
    }

    private function has_token_constant() {
        return defined('BRIZ_GITHUB_TOKEN')
            && is_string(constant('BRIZ_GITHUB_TOKEN'))
            && '' !== trim((string) constant('BRIZ_GITHUB_TOKEN'));
    }

    private function get_effective_token($settings) {
        if ($this->has_token_constant()) {
            return trim((string) constant('BRIZ_GITHUB_TOKEN'));
        }
        return isset($settings['github_token']) && is_string($settings['github_token'])
            ? trim($settings['github_token'])
            : '';
    }

    public function register_settings_page() {
        add_options_page(
            'Отчёты БРИЗ (PDF)',
            'Отчёты БРИЗ',
            'manage_options',
            'briz-audit-report',
            [$this, 'render_settings_page']
        );
    }

    public function register_settings() {
        register_setting(
            'briz_audit_report_group',
            BRIZ_AUDIT_REPORT_OPTION,
            [
                'type'              => 'array',
                'sanitize_callback' => [$this, 'sanitize_settings'],
                'default'           => $this->get_defaults(),
            ]
        );
    }

    public function sanitize_settings($input) {
        $existing = $this->get_settings();
        $defaults = $this->get_defaults();
        $input    = is_array($input) ? $input : [];

        $repo_raw = isset($input['github_repo']) && is_string($input['github_repo']) ? $input['github_repo'] : '';
        $repo     = trim(sanitize_text_field($repo_raw), " \t\n\r\0\x0B/");
        if (!preg_match('/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/', $repo)) {
            $repo = $defaults['github_repo'];
        }

        $branch_raw = isset($input['github_branch']) && is_string($input['github_branch']) ? $input['github_branch'] : '';
        $branch     = trim(sanitize_text_field($branch_raw));
        if ('' === $branch) {
            $branch = $defaults['github_branch'];
        }

        $workflow_raw = isset($input['github_workflow']) && is_string($input['github_workflow']) ? $input['github_workflow'] : '';
        $workflow     = sanitize_file_name($workflow_raw);
        if ('' === $workflow) {
            $workflow = $defaults['github_workflow'];
        }

        $clear_token = !empty($input['clear_github_token']);
        $new_token   = isset($input['github_token']) && is_string($input['github_token']) ? trim($input['github_token']) : '';
        if ($clear_token) {
            $token = '';
        } elseif ('' !== $new_token) {
            $token = $new_token;
        } else {
            $token = isset($existing['github_token']) && is_string($existing['github_token']) ? $existing['github_token'] : '';
        }

        $domains_raw = isset($input['allowed_domains']) && is_string($input['allowed_domains'])
            ? strtolower(sanitize_text_field($input['allowed_domains']))
            : '';
        $domains     = array_filter(array_map('trim', explode(',', $domains_raw)));

        $cooldown = isset($input['cooldown_seconds']) && is_scalar($input['cooldown_seconds'])
            ? (int) $input['cooldown_seconds']
            : $defaults['cooldown_seconds'];
        $cooldown = max(0, min(300, $cooldown));

        return [
            'github_repo'      => $repo,
            'github_branch'    => $branch,
            'github_workflow'  => $workflow,
            'github_token'     => $token,
            'allowed_domains'  => implode(', ', $domains),
            'cooldown_seconds' => $cooldown,
        ];
    }

    public function render_settings_page() {
        if (!current_user_can('manage_options')) {
            return;
        }
        $settings     = $this->get_settings();
        $has_const    = $this->has_token_constant();
        $saved_token  = isset($settings['github_token']) && is_string($settings['github_token']) ? $settings['github_token'] : '';
        $has_saved    = '' !== trim($saved_token);
        $github_repo  = isset($settings['github_repo']) && is_string($settings['github_repo']) ? $settings['github_repo'] : '';
        $github_branch = isset($settings['github_branch']) && is_string($settings['github_branch']) ? $settings['github_branch'] : '';
        $github_wf    = isset($settings['github_workflow']) && is_string($settings['github_workflow']) ? $settings['github_workflow'] : '';
        $domains_val  = isset($settings['allowed_domains']) && is_string($settings['allowed_domains']) ? $settings['allowed_domains'] : '';
        $cooldown_val = isset($settings['cooldown_seconds']) && is_scalar($settings['cooldown_seconds']) ? (int) $settings['cooldown_seconds'] : 15;
        $test_url     = esc_url_raw(rest_url('briz-report/v1/test-connection'));
        $rest_nonce   = wp_create_nonce('wp_rest');
        ?>
        <div class="wrap">
            <h1>БРИЗ — Генератор PDF-отчётов</h1>
            <p>Вставьте на нужную страницу шорткод <code>[briz_audit_report]</code>. Форма доступна только авторизованным пользователям WordPress, а PDF отправляется автоматически на email из профиля пользователя.</p>

            <form method="post" action="options.php">
                <?php settings_fields('briz_audit_report_group'); ?>
                <table class="form-table" role="presentation">
                    <tr>
                        <th scope="row"><label for="briz_github_repo">Репозиторий GitHub</label></th>
                        <td>
                            <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[github_repo]" id="briz_github_repo" type="text" class="regular-text" value="<?php echo esc_attr($github_repo); ?>" required />
                            <p class="description">Формат: <code>owner/repo</code> (например, <code>cerikopik-v2/audit-report</code>).</p>
                        </td>
                    </tr>
                    <tr>
                        <th scope="row"><label for="briz_github_branch">Ветка</label></th>
                        <td>
                            <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[github_branch]" id="briz_github_branch" type="text" class="regular-text" value="<?php echo esc_attr($github_branch); ?>" required />
                        </td>
                    </tr>
                    <tr>
                        <th scope="row"><label for="briz_github_workflow">Файл workflow</label></th>
                        <td>
                            <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[github_workflow]" id="briz_github_workflow" type="text" class="regular-text" value="<?php echo esc_attr($github_wf); ?>" required />
                            <p class="description">Имя файла из папки <code>.github/workflows/</code> (по умолчанию <code>generate-report.yml</code>).</p>
                        </td>
                    </tr>
                    <tr>
                        <th scope="row"><label for="briz_github_token">GitHub Token (Fine-grained PAT)</label></th>
                        <td>
                            <?php if ($has_const) : ?>
                                <p><strong>Используется константа <code>BRIZ_GITHUB_TOKEN</code> из <code>wp-config.php</code>.</strong></p>
                            <?php else : ?>
                                <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[github_token]" id="briz_github_token" type="password" class="regular-text" value="" autocomplete="new-password" placeholder="<?php echo $has_saved ? 'Токен сохранён (оставьте пустым, чтобы не менять)' : 'Вставьте github_pat_...'; ?>" />
                                <?php if ($has_saved) : ?>
                                    <label style="display:block;margin-top:6px;">
                                        <input type="checkbox" name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[clear_github_token]" value="1" />
                                        Удалить сохранённый токен
                                    </label>
                                <?php endif; ?>
                                <p class="description">Права токена: только репозиторий отчётов, разрешение <strong>Actions: Read and write</strong>.</p>
                            <?php endif; ?>
                        </td>
                    </tr>
                    <tr>
                        <th scope="row"><label for="briz_allowed_domains">Разрешённые домены email</label></th>
                        <td>
                            <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[allowed_domains]" id="briz_allowed_domains" type="text" class="regular-text" value="<?php echo esc_attr($domains_val); ?>" placeholder="burservis.ru, burworld.ru" />
                            <p class="description">Необязательно. Если указано через запятую, отчёты будут отправляться только на указанные корпоративные домены.</p>
                        </td>
                    </tr>
                    <tr>
                        <th scope="row"><label for="briz_cooldown_seconds">Пауза между запросами (сек)</label></th>
                        <td>
                            <input name="<?php echo esc_attr(BRIZ_AUDIT_REPORT_OPTION); ?>[cooldown_seconds]" id="briz_cooldown_seconds" type="number" min="0" max="300" class="small-text" value="<?php echo esc_attr((string) $cooldown_val); ?>" />
                            <p class="description">Защита от случайных повторных нажатий одним пользователем (0–300 сек).</p>
                        </td>
                    </tr>
                </table>

                <?php submit_button('Сохранить настройки'); ?>
            </form>

            <hr />
            <h2>Проверка подключения к GitHub</h2>
            <p>После сохранения настроек нажмите кнопку ниже, чтобы убедиться, что токен видит workflow <code><?php echo esc_html($github_wf); ?></code>.</p>
            <button type="button" id="briz-test-github" class="button button-secondary">Проверить подключение к GitHub</button>
            <span id="briz-test-result" style="margin-left:10px;font-weight:600;"></span>

            <script>
            (function () {
                var btn = document.getElementById('briz-test-github');
                var out = document.getElementById('briz-test-result');
                if (!btn || !out) return;
                btn.addEventListener('click', function () {
                    btn.disabled = true;
                    out.style.color = '#334155';
                    out.textContent = 'Проверка...';
                    fetch(<?php echo wp_json_encode($test_url); ?>, {
                        method: 'POST',
                        credentials: 'same-origin',
                        headers: {
                            'X-WP-Nonce': <?php echo wp_json_encode($rest_nonce); ?>,
                            'Content-Type': 'application/json'
                        }
                    })
                    .then(function (r) {
                        return r.text().then(function (t) {
                            var d = null;
                            try {
                                d = JSON.parse(t);
                            } catch (e) {}
                            return { ok: r.ok, status: r.status, data: d };
                        });
                    })
                    .then(function (res) {
                        if (res.ok && res.data && res.data.success) {
                            out.style.color = '#065F46';
                            out.textContent = res.data.message;
                        } else {
                            out.style.color = '#B91C1C';
                            out.textContent = (res.data && res.data.message)
                                ? res.data.message
                                : ('Ошибка сервера (HTTP ' + res.status + ')');
                        }
                    })
                    .catch(function () {
                        out.style.color = '#B91C1C';
                        out.textContent = 'Сетевая ошибка при обращении к WordPress REST API.';
                    })
                    .finally(function () { btn.disabled = false; });
                });
            })();
            </script>
        </div>
        <?php
    }

    public function register_assets() {
        wp_register_style(
            'briz-audit-report-form',
            BRIZ_AUDIT_REPORT_URL . 'assets/form.css',
            [],
            BRIZ_AUDIT_REPORT_VERSION
        );
        wp_register_script(
            'briz-audit-report-form',
            BRIZ_AUDIT_REPORT_URL . 'assets/form.js',
            [],
            BRIZ_AUDIT_REPORT_VERSION,
            true
        );
    }

    public function render_shortcode($atts = [], $content = null) {
        wp_enqueue_style('briz-audit-report-form');

        if (!is_user_logged_in()) {
            $redirect_url = get_permalink();
            if (!is_string($redirect_url)) {
                $redirect_url = '';
            }
            $login_url = wp_login_url($redirect_url);
            return '<div class="briz-report-auth-notice">Для формирования отчёта необходимо <a href="' . esc_url($login_url) . '">войти в систему</a>.</div>';
        }

        wp_enqueue_script('briz-audit-report-form');

        wp_localize_script(
            'briz-audit-report-form',
            'brizReportConfig',
            [
                'restUrl' => esc_url_raw(rest_url('briz-report/v1/request')),
                'nonce'   => wp_create_nonce('wp_rest'),
            ]
        );

        $user       = wp_get_current_user();
        $display    = isset($user->display_name) && is_string($user->display_name) ? $user->display_name : '';
        $login      = isset($user->user_login) && is_string($user->user_login) ? $user->user_login : '';
        $user_name  = '' !== $display ? $display : $login;
        $user_email = isset($user->user_email) && is_string($user->user_email) ? trim($user->user_email) : '';

        ob_start();
        ?>
        <div class="briz-report-card">
            <div class="briz-report-header">
                <div class="briz-report-badge">БРИЗ · PDF-отчёт</div>
                <h3 class="briz-report-title">Сформировать отчёт по проверке</h3>
                <p class="briz-report-subtitle">Укажите раздел и номер записи в системе БРИЗ. Готовый PDF-документ будет сформирован и отправлен на вашу корпоративную почту.</p>
            </div>

            <div class="briz-report-recipient">
                <span class="briz-report-recipient-label">Получатель:</span>
                <strong><?php echo esc_html($user_name); ?></strong>
                <?php if ('' !== $user_email) : ?>
                    <span class="briz-report-email-pill"><?php echo esc_html($user_email); ?></span>
                <?php else : ?>
                    <span class="briz-report-email-missing">В профиле не указан email — обратитесь к администратору</span>
                <?php endif; ?>
            </div>

            <form class="briz-report-form" data-briz-report-form novalidate>
                <div class="briz-report-field">
                    <span class="briz-report-label">1. Раздел в БРИЗ</span>
                    <div class="briz-report-radio-grid">
                        <label class="briz-report-radio-card">
                            <input type="radio" name="entity_type" value="audits" checked />
                            <span class="briz-report-radio-body">
                                <span class="briz-report-radio-title">Аудиты</span>
                                <span class="briz-report-radio-desc">Все типы аудитов и проверок</span>
                            </span>
                        </label>
                        <label class="briz-report-radio-card">
                            <input type="radio" name="entity_type" value="management-tools" />
                            <span class="briz-report-radio-body">
                                <span class="briz-report-radio-title">Инструменты для руководителей</span>
                                <span class="briz-report-radio-desc">Проверки и протоколы совещаний</span>
                            </span>
                        </label>
                    </div>
                </div>

                <div class="briz-report-field">
                    <label class="briz-report-label" for="briz-record-number">2. Номер записи</label>
                    <input
                        id="briz-record-number"
                        name="record_number"
                        type="text"
                        inputmode="numeric"
                        class="briz-report-input"
                        placeholder="Например: 3934"
                        autocomplete="off"
                        required
                        <?php echo '' === $user_email ? 'disabled' : ''; ?>
                    />
                    <span class="briz-report-hint">Введите числовой номер из БРИЗ (например, <code>3934</code> или <code>10003</code>).</span>
                </div>

                <div class="briz-report-actions">
                    <button type="submit" class="briz-report-submit" <?php echo '' === $user_email ? 'disabled' : ''; ?>>
                        Сформировать и отправить PDF
                    </button>
                </div>

                <div class="briz-report-status" data-briz-report-status aria-live="polite" hidden></div>
            </form>
        </div>
        <?php
        return ob_get_clean();
    }

    public function register_rest_routes() {
        register_rest_route(
            'briz-report/v1',
            '/request',
            [
                'methods'             => 'POST',
                'callback'            => [$this, 'handle_report_request'],
                'permission_callback' => function () {
                    return is_user_logged_in();
                },
            ]
        );

        register_rest_route(
            'briz-report/v1',
            '/test-connection',
            [
                'methods'             => 'POST',
                'callback'            => [$this, 'handle_test_connection'],
                'permission_callback' => function () {
                    return current_user_can('manage_options');
                },
            ]
        );
    }

    public function handle_test_connection() {
        $settings = $this->get_settings();
        $token    = $this->get_effective_token($settings);
        if ('' === $token) {
            return new WP_Error('missing_token', 'Не задан GitHub Token в настройках плагина.', ['status' => 400]);
        }

        $repo     = isset($settings['github_repo']) && is_string($settings['github_repo']) ? $settings['github_repo'] : '';
        $wf_name_cfg = isset($settings['github_workflow']) && is_string($settings['github_workflow']) ? $settings['github_workflow'] : '';
        $workflow = rawurlencode($wf_name_cfg);
        $url      = "https://api.github.com/repos/{$repo}/actions/workflows/{$workflow}";

        $resp = wp_remote_get(
            $url,
            [
                'timeout' => 15,
                'headers' => [
                    'Accept'               => 'application/vnd.github+json',
                    'Authorization'        => 'Bearer ' . $token,
                    'X-GitHub-Api-Version' => '2022-11-28',
                    'User-Agent'           => 'LifeBurservis-WordPress/' . BRIZ_AUDIT_REPORT_VERSION,
                ],
            ]
        );

        if (is_wp_error($resp)) {
            return new WP_Error('github_network_error', 'Сетевая ошибка: ' . $resp->get_error_message(), ['status' => 502]);
        }

        $code = (int) wp_remote_retrieve_response_code($resp);
        $body = json_decode((string) wp_remote_retrieve_body($resp), true);

        if (200 === $code && is_array($body)) {
            $wf_name = isset($body['name']) ? $body['name'] : $settings['github_workflow'];
            $state   = isset($body['state']) ? $body['state'] : 'unknown';
            return rest_ensure_response([
                'success' => true,
                'message' => "Подключение успешно! Workflow «{$wf_name}» найден (статус: {$state}).",
            ]);
        }

        $gh_msg = is_array($body) && !empty($body['message']) ? $body['message'] : 'неизвестный ответ';
        return new WP_Error(
            'github_api_error',
            "GitHub вернул HTTP {$code}: {$gh_msg}",
            ['status' => 400]
        );
    }

    public function handle_report_request($request) {
        $settings = $this->get_settings();
        $token    = $this->get_effective_token($settings);
        if ('' === $token) {
            return new WP_Error(
                'plugin_not_configured',
                'Сервис генерации отчётов не настроен (отсутствует токен GitHub). Обратитесь к администратору.',
                ['status' => 503]
            );
        }

        $user       = wp_get_current_user();
        $raw_email  = isset($user->user_email) && is_string($user->user_email) ? $user->user_email : '';
        $user_email = sanitize_email($raw_email);
        if ('' === $user_email || !is_email($user_email)) {
            return new WP_Error(
                'missing_user_email',
                'В вашей учётной записи WordPress не указан корректный email.',
                ['status' => 400]
            );
        }

        $allowed_domains = isset($settings['allowed_domains']) && is_string($settings['allowed_domains'])
            ? trim($settings['allowed_domains'])
            : '';
        if ('' !== $allowed_domains) {
            $allowed = array_filter(array_map('trim', explode(',', strtolower($allowed_domains))));
            $parts   = explode('@', strtolower($user_email));
            $domain  = count($parts) === 2 ? $parts[1] : '';
            if (!in_array($domain, $allowed, true)) {
                return new WP_Error(
                    'domain_not_allowed',
                    'Отправка отчётов разрешена только на корпоративную почту (' . implode(', ', $allowed) . ').',
                    ['status' => 403]
                );
            }
        }

        $params = [];
        if (is_object($request) && method_exists($request, 'get_json_params')) {
            $params = $request->get_json_params();
        }
        if (!is_array($params) && is_object($request) && method_exists($request, 'get_params')) {
            $params = $request->get_params();
        }
        if (!is_array($params)) {
            $params = [];
        }
        $entity_type = isset($params['entity_type']) && is_scalar($params['entity_type'])
            ? sanitize_text_field((string) $params['entity_type'])
            : '';
        $raw_number  = isset($params['record_number']) && is_scalar($params['record_number'])
            ? sanitize_text_field((string) $params['record_number'])
            : '';

        if (!in_array($entity_type, ['audits', 'management-tools'], true)) {
            return new WP_Error('invalid_type', 'Выберите корректный раздел проверки.', ['status' => 400]);
        }

        $record_number = '';
        if (preg_match('/\d+/', $raw_number, $matches)) {
            $record_number = $matches[0];
        }
        if (!preg_match('/^\d{1,10}$/', $record_number)) {
            return new WP_Error('invalid_number', 'Укажите корректный числовой номер записи (например, 3934).', ['status' => 400]);
        }

        $cooldown = isset($settings['cooldown_seconds']) && is_scalar($settings['cooldown_seconds']) ? (int) $settings['cooldown_seconds'] : 15;
        $cd_key   = 'briz_report_cd_' . (int) $user->ID;
        if ($cooldown > 0 && get_transient($cd_key)) {
            return new WP_Error(
                'rate_limited',
                "Подождите {$cooldown} сек. перед следующим запросом отчёта.",
                ['status' => 429]
            );
        }

        $display        = isset($user->display_name) && is_string($user->display_name) ? $user->display_name : '';
        $login          = isset($user->user_login) && is_string($user->user_login) ? $user->user_login : '';
        $requester_name = '' !== $display ? $display : $login;
        $repo           = isset($settings['github_repo']) && is_string($settings['github_repo']) ? $settings['github_repo'] : '';
        $branch         = isset($settings['github_branch']) && is_string($settings['github_branch']) ? $settings['github_branch'] : 'main';
        $wf_cfg         = isset($settings['github_workflow']) && is_string($settings['github_workflow']) ? $settings['github_workflow'] : '';
        $workflow       = rawurlencode($wf_cfg);
        $dispatch_url   = "https://api.github.com/repos/{$repo}/actions/workflows/{$workflow}/dispatches";

        $payload = [
            'ref'    => $branch,
            'inputs' => [
                'entity_type'     => $entity_type,
                'record_number'   => $record_number,
                'recipient_email' => $user_email,
                'requester_name'  => $requester_name,
            ],
        ];

        $encoded_body = wp_json_encode($payload);
        if (false === $encoded_body) {
            return new WP_Error(
                'json_encode_failed',
                'Не удалось подготовить данные запроса.',
                ['status' => 500]
            );
        }

        $resp = wp_remote_post(
            $dispatch_url,
            [
                'timeout' => 20,
                'headers' => [
                    'Accept'               => 'application/vnd.github+json',
                    'Authorization'        => 'Bearer ' . $token,
                    'X-GitHub-Api-Version' => '2022-11-28',
                    'Content-Type'         => 'application/json; charset=utf-8',
                    'User-Agent'           => 'LifeBurservis-WordPress/' . BRIZ_AUDIT_REPORT_VERSION,
                ],
                'body'    => $encoded_body,
            ]
        );

        if (is_wp_error($resp)) {
            return new WP_Error(
                'github_dispatch_network',
                'Не удалось связаться со службой генерации отчётов: ' . $resp->get_error_message(),
                ['status' => 502]
            );
        }

        $code = (int) wp_remote_retrieve_response_code($resp);
        if ($code >= 200 && $code < 300) {
            if ($cooldown > 0) {
                set_transient($cd_key, 1, $cooldown);
            }
            $type_label = ('audits' === $entity_type) ? 'аудиту' : 'проверке';
            return rest_ensure_response([
                'success' => true,
                'message' => "Запрос принят! Отчёт по {$type_label} № {$record_number} формируется и придёт на {$user_email} примерно через 1–2 минуты.",
            ]);
        }

        $body   = json_decode((string) wp_remote_retrieve_body($resp), true);
        $gh_msg = is_array($body) && !empty($body['message']) ? $body['message'] : "HTTP {$code}";
        return new WP_Error(
            'github_dispatch_failed',
            "Не удалось запустить генерацию отчёта ({$gh_msg}). Обратитесь к администратору.",
            ['status' => 502]
        );
    }
}

}

if (class_exists('Briz_Audit_Report_Plugin', false)) {
    add_action('plugins_loaded', ['Briz_Audit_Report_Plugin', 'instance']);
}
