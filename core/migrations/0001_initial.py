import core.models
import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Category',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(unique=True, verbose_name='код')),
                ('name', models.CharField(max_length=100, verbose_name='название')),
            ],
            options={
                'verbose_name': 'категория вещей',
                'verbose_name_plural': 'категории вещей',
                'ordering': ['name'],
            },
        ),
        migrations.CreateModel(
            name='Restriction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(unique=True, verbose_name='код')),
                ('name', models.CharField(max_length=150, verbose_name='название')),
            ],
            options={
                'verbose_name': 'ограничение',
                'verbose_name_plural': 'ограничения',
            },
        ),
        migrations.CreateModel(
            name='Rule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('order', models.PositiveSmallIntegerField(default=0, verbose_name='порядок')),
                ('condition', models.CharField(choices=[('age_out_of_range', 'Возраст вне диапазона группы'), ('activity_at_venue', 'Вид занятия на площадке'), ('outdoor_months', 'Занятие на улице в указанные месяцы'), ('height_given', 'Указан рост участника'), ('restriction', 'Указано ограничение'), ('shoe_size_known', 'Известен размер обуви')], max_length=30, verbose_name='условие')),
                ('condition_params', models.JSONField(blank=True, default=dict, verbose_name='параметры условия')),
                ('action', models.CharField(choices=[('suggest_other_group', 'Показать возрастное условие и предложить другую группу'), ('add_items', 'Добавить вещи в список'), ('filter_height', 'Оставить модели по росту (включая границы)'), ('exclude_without_feature', 'Исключить модели без признака и с неизвестным значением'), ('filter_shoes', 'Оставить обувь нужного размера, нескользящую, со стелькой из шаблона')], max_length=30, verbose_name='действие')),
                ('action_params', models.JSONField(blank=True, default=dict, verbose_name='параметры действия')),
                ('explanation', models.CharField(max_length=255, verbose_name='пояснение для участника')),
                ('active', models.BooleanField(default=True, verbose_name='действует')),
            ],
            options={
                'verbose_name': 'правило подбора',
                'verbose_name_plural': 'правила подбора',
                'ordering': ['order', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Seller',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(unique=True, verbose_name='код')),
                ('name', models.CharField(max_length=150, verbose_name='название')),
                ('site_url', models.URLField(blank=True, verbose_name='сайт')),
                ('sbp_supported', models.BooleanField(default=False, verbose_name='поддерживает переход для оплаты через СБП')),
                ('checkout_url', models.CharField(blank=True, help_text='Шаблон адреса, {order} заменяется номером заказа, {items} — кодами товаров', max_length=255, verbose_name='адрес страницы оплаты')),
                ('available', models.BooleanField(default=True, verbose_name='доступен')),
                ('last_sync', models.DateTimeField(blank=True, null=True, verbose_name='последнее обновление каталога')),
            ],
            options={
                'verbose_name': 'продавец',
                'verbose_name_plural': 'продавцы',
            },
        ),
        migrations.CreateModel(
            name='Group',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200, verbose_name='название')),
                ('activity', models.CharField(max_length=100, verbose_name='вид занятия')),
                ('venue', models.CharField(choices=[('park', 'Парк'), ('pool', 'Бассейн'), ('hall', 'Зал')], max_length=10, verbose_name='площадка')),
                ('outdoor', models.BooleanField(default=False, verbose_name='на улице')),
                ('district', models.CharField(max_length=100, verbose_name='район')),
                ('address', models.CharField(max_length=255, verbose_name='адрес')),
                ('date', models.DateField(verbose_name='дата занятия')),
                ('weekday', models.PositiveSmallIntegerField(choices=[(0, 'Понедельник'), (1, 'Вторник'), (2, 'Среда'), (3, 'Четверг'), (4, 'Пятница'), (5, 'Суббота'), (6, 'Воскресенье')], editable=False, verbose_name='день недели')),
                ('time', models.TimeField(verbose_name='время')),
                ('cost', models.DecimalField(decimal_places=2, default=0, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0'))], verbose_name='стоимость, руб.')),
                ('age_min', models.PositiveSmallIntegerField(default=55, verbose_name='возраст от')),
                ('age_max', models.PositiveSmallIntegerField(default=120, verbose_name='возраст до')),
                ('benefits', models.CharField(blank=True, max_length=255, verbose_name='льготы')),
                ('seats_total', models.PositiveIntegerField(verbose_name='всего мест')),
                ('seats_free', models.PositiveIntegerField(verbose_name='свободных мест')),
            ],
            options={
                'verbose_name': 'группа',
                'verbose_name_plural': 'группы',
                'ordering': ['date', 'time'],
                'constraints': [models.CheckConstraint(condition=models.Q(('seats_free__gte', 0), ('seats_free__lte', models.F('seats_total'))), name='group_seats_bounds'), models.CheckConstraint(condition=models.Q(('cost__gte', 0)), name='group_cost_nonneg'), models.CheckConstraint(condition=models.Q(('age_min__lte', models.F('age_max'))), name='group_age_range')],
            },
        ),
        migrations.CreateModel(
            name='Enrollment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('status', models.CharField(choices=[('active', 'Активна'), ('cancelled', 'Отменена')], default='active', max_length=10, verbose_name='состояние')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='создана')),
                ('cancelled_at', models.DateTimeField(blank=True, null=True, verbose_name='отменена')),
                ('group', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='enrollments', to='core.group', verbose_name='группа')),
            ],
            options={
                'verbose_name': 'запись',
                'verbose_name_plural': 'записи',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='Order',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('status', models.CharField(choices=[('created', 'Создан'), ('paid', 'Оплачен'), ('cancelled', 'Отменён')], default='created', max_length=10)),
                ('total', models.DecimalField(decimal_places=2, max_digits=10)),
                ('enrollment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='orders', to='core.enrollment')),
                ('seller', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.seller')),
            ],
            options={
                'verbose_name': 'заказ',
                'verbose_name_plural': 'заказы',
            },
        ),
        migrations.CreateModel(
            name='Participant',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('age', models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(120)], verbose_name='возраст')),
                ('height_cm', models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(50), django.core.validators.MaxValueValidator(250)], verbose_name='рост, см')),
                ('shoe_size', models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(30), django.core.validators.MaxValueValidator(50)], verbose_name='размер обуви')),
                ('budget', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True, validators=[django.core.validators.MinValueValidator(Decimal('0'))], verbose_name='бюджет, руб.')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='participant', to=settings.AUTH_USER_MODEL)),
                ('restrictions', models.ManyToManyField(blank=True, to='core.restriction', verbose_name='ограничения')),
            ],
            options={
                'verbose_name': 'участник',
                'verbose_name_plural': 'участники',
            },
        ),
        migrations.AddField(
            model_name='enrollment',
            name='participant',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='enrollments', to='core.participant', verbose_name='участник'),
        ),
        migrations.CreateModel(
            name='Product',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.PositiveIntegerField(unique=True, verbose_name='код товара')),
                ('name', models.CharField(max_length=200, verbose_name='название')),
                ('characteristics', models.CharField(blank=True, max_length=500, verbose_name='характеристики')),
                ('price', models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))], verbose_name='цена, руб.')),
                ('in_stock', models.BooleanField(default=True, verbose_name='в продаже')),
                ('discount_percent', models.PositiveSmallIntegerField(default=0, validators=[django.core.validators.MaxValueValidator(100)], verbose_name='льготная скидка, %')),
                ('discount_condition', models.CharField(blank=True, max_length=255, verbose_name='условия льготной скидки')),
                ('discount_min_age', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='скидка с возраста')),
                ('discount_confirmed', models.BooleanField(default=False, verbose_name='скидка подтверждена')),
                ('updated_at', models.DateTimeField(verbose_name='время обновления предложения')),
                ('url', models.URLField(blank=True, verbose_name='карточка товара')),
                ('height_min', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='рост от, см')),
                ('height_max', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='рост до, см')),
                ('shock_absorbing', models.BooleanField(blank=True, null=True, verbose_name='амортизация')),
                ('shoe_size', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='размер обуви')),
                ('non_slip', models.BooleanField(blank=True, null=True, verbose_name='нескользящая подошва')),
                ('insole', models.CharField(blank=True, max_length=100, verbose_name='стелька')),
                ('light', models.BooleanField(blank=True, null=True, verbose_name='лёгкий')),
                ('has_button', models.BooleanField(blank=True, null=True, verbose_name='с кнопкой')),
                ('category', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='products', to='core.category', verbose_name='категория')),
                ('seller', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='products', to='core.seller', verbose_name='продавец')),
            ],
            options={
                'verbose_name': 'товар',
                'verbose_name_plural': 'товары (витрина)',
                'ordering': ['category', 'price', 'code'],
            },
        ),
        migrations.CreateModel(
            name='OrderLine',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('price', models.DecimalField(decimal_places=2, max_digits=10)),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.order')),
                ('product', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.product')),
            ],
        ),
        migrations.CreateModel(
            name='ShareLink',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('token', models.CharField(default=core.models._token, max_length=64, unique=True)),
                ('created_at', models.DateTimeField()),
                ('expires_at', models.DateTimeField()),
                ('revoked_at', models.DateTimeField(blank=True, null=True)),
                ('enrollment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='share_links', to='core.enrollment')),
            ],
        ),
        migrations.CreateModel(
            name='GroupItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('required', models.BooleanField(default=True, verbose_name='обязательная')),
                ('insole', models.CharField(blank=True, max_length=100, verbose_name='стелька (для обуви)')),
                ('note', models.CharField(blank=True, max_length=255, verbose_name='пояснение')),
                ('category', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.category', verbose_name='категория')),
                ('group', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='items', to='core.group', verbose_name='группа')),
            ],
            options={
                'verbose_name': 'вещь из шаблона',
                'verbose_name_plural': 'шаблон списка вещей',
                'unique_together': {('group', 'category')},
            },
        ),
        migrations.CreateModel(
            name='ItemMark',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('owned', models.BooleanField(default=False, verbose_name='уже есть')),
                ('wanted', models.BooleanField(default=False, verbose_name='добавлена в корзину')),
                ('category', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='core.category')),
                ('enrollment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='marks', to='core.enrollment')),
            ],
            options={
                'unique_together': {('enrollment', 'category')},
            },
        ),
        migrations.AddConstraint(
            model_name='enrollment',
            constraint=models.UniqueConstraint(condition=models.Q(('status', 'active')), fields=('participant', 'group'), name='one_active_enrollment'),
        ),
        migrations.AddConstraint(
            model_name='participant',
            constraint=models.CheckConstraint(condition=models.Q(('height_cm__isnull', True), ('height_cm__gt', 0), _connector='OR'), name='participant_height_positive'),
        ),
        migrations.AddConstraint(
            model_name='participant',
            constraint=models.CheckConstraint(condition=models.Q(('shoe_size__isnull', True), models.Q(('shoe_size__gte', 30), ('shoe_size__lte', 50)), _connector='OR'), name='participant_shoe_bounds'),
        ),
        migrations.AddConstraint(
            model_name='participant',
            constraint=models.CheckConstraint(condition=models.Q(('budget__isnull', True), ('budget__gte', 0), _connector='OR'), name='participant_budget_nonneg'),
        ),
        migrations.AddIndex(
            model_name='product',
            index=models.Index(fields=['category', 'in_stock', 'price', 'code'], name='core_produc_categor_4b3d46_idx'),
        ),
        migrations.AddConstraint(
            model_name='product',
            constraint=models.CheckConstraint(condition=models.Q(('price__gt', 0)), name='product_price_positive'),
        ),
    ]
