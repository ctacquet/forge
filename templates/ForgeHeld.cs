using System;
using Sandbox;

/// <summary>
/// What a hand holds, as Forge sbox makes it: a gun, something to strike with, or something to use.
/// It adds to s&amp;box's own weapon the sway of the view, aiming down the sights, the blow and the use.
/// This file is yours: Forge sbox writes it once and does not touch it again.
/// </summary>
[Title( "Held Object" ), Group( "Forge" ), Icon( "back_hand" )]
public class ForgeHeld : BaseCombatWeapon
{
	public enum Does { Shoot, Swing, Use }

	/// <summary>What attack1 does.</summary>
	[Property] public Does Kind { get; set; } = Does.Shoot;

	/// <summary>Attack2 brings the sights before the eye.</summary>
	[Property] public bool Aims { get; set; }

	/// <summary>Seconds from the click to the blow, or to the sip.</summary>
	[Property] public float HitTime { get; set; } = .2f;

	/// <summary>How far a blow reaches, and what it does.</summary>
	[Property] public float Reach { get; set; } = 80f;
	[Property] public float BlowDamage { get; set; } = 25f;
	[Property] public float BlowForce { get; set; } = 500f;

	/// <summary>Horizontal field of view the object is drawn for, whatever the player's own is.</summary>
	[Property] public float ViewField { get; set; } = 80f;

	/// <summary>The keys 1 to 9 change what is in the hands. Turn it off when your game has its own way.</summary>
	[Property] public bool SlotKeys { get; set; } = true;

	/// <summary>What shows while nobody holds it.</summary>
	[Property] public GameObject Dropped { get; set; }

	/// <summary>Called on the owner when a use takes effect: a drink, a bandage.</summary>
	public Action<ForgeHeld> OnUsed { get; set; }

	public bool IsAiming => Aims && !IsReloading && Input.Down( "attack2" );

	TimeUntil _effect;
	bool _waiting;
	TimeSince _busy = 10f;
	float _aim, _stride, _moving;
	Angles _looked, _sway;

	public override Vector2 CurrentSpread => base.CurrentSpread * MathX.Lerp( 1f, .25f, _aim );

	public override void PrimaryAttack()
	{
		_busy = 0;
		if ( Kind == Does.Shoot )
		{
			base.PrimaryAttack();
			return;
		}

		ShootEffects();
		_effect = HitTime;
		_waiting = true;
	}

	protected override void Think()
	{
		if ( SlotKeys && Inventory.IsValid() )
		{
			for ( var i = 0; i < 9; i++ )
			{
				if ( Input.Pressed( $"Slot{i + 1}" ) && Inventory.GetSlot( i ) is { } other && other != this )
					Inventory.Switch( other );
			}
		}

		if ( IsReloading ) _busy = 0;
		if ( !_waiting || _effect > 0 ) return;

		_waiting = false;
		if ( Kind == Does.Swing )
			ImpactEffect( ShootBullet( distance: Reach, radius: 8f, damage: BlowDamage, force: BlowForce ) );
		else
			OnUsed?.Invoke( this );
	}

	protected override void OnHolstered()
	{
		_waiting = false;
		_aim = 0;
		base.OnHolstered();
	}

	protected override void OnUpdate()
	{
		base.OnUpdate();
		if ( Dropped.IsValid() ) Dropped.Enabled = !IsHeld;
	}

	protected override void PlaceViewModel( CameraComponent camera, in CameraView view )
	{
		if ( !ViewModel.IsValid() ) return;

		var player = Owner;

		// the arms of the first person are not for a camera that stands behind the player
		camera.RenderExcludeTags.Set( "firstperson", player is { ThirdPerson: true } );
		var speed = player.IsValid() && player.IsOnGround ? player.Velocity.WithZ( 0 ).Length : 0f;
		var sprints = speed > 150f && Input.Down( "run" ) && _busy > .4f && !IsAiming;

		_aim = MathX.Lerp( _aim, IsAiming ? 1f : 0f, (Time.Delta * 14f).Clamp( 0f, 1f ) );
		_moving = MathX.Lerp( _moving, sprints ? 0f : (speed / 200f).Clamp( 0f, 1f ), (Time.Delta * 8f).Clamp( 0f, 1f ) );
		_stride += Time.Delta * (5f + speed * .025f);

		// the object lags a little behind the look
		var look = view.Rotation.Angles();
		var turned = (look - _looked).Normal;
		_looked = look;
		var wanted = new Angles( (-turned.pitch * .5f).Clamp( -3f, 3f ), (-turned.yaw * .5f).Clamp( -3f, 3f ), 0 );
		_sway = Angles.Lerp( _sway, wanted, (Time.Delta * 9f).Clamp( 0f, 1f ) );

		var calm = MathX.Lerp( 1f, .15f, _aim );
		var bob = new Vector3( 0, MathF.Sin( _stride ) * .28f, -MathF.Abs( MathF.Cos( _stride ) ) * .26f ) * _moving * calm;
		ViewModel.WorldPosition = view.Position + view.Rotation * bob;
		ViewModel.WorldRotation = view.Rotation * new Angles( _sway.pitch * calm, _sway.yaw * calm, MathF.Sin( _stride ) * .5f * _moving * calm ).ToRotation();

		// drawn deeper or flatter, so that it looks the same whatever the field of view
		var tan = MathF.Tan( ViewField.Clamp( 40f, 120f ).DegreeToRadian() * .5f ) * (9f / 16f);
		var screen = camera.ScreenRect;
		if ( camera.FovAxis == CameraComponent.Axis.Horizontal && screen.Width > 0 && screen.Height > 0 )
			tan *= screen.Width / screen.Height;
		ViewModel.WorldScale = new Vector3( tan / MathF.Tan( view.FieldOfView.Clamp( 1f, 170f ).DegreeToRadian() * .5f ), 1f, 1f );

		if ( ViewModel.GetComponentInChildren<BaseWeaponModel>()?.Renderer is not { } drawn ) return;
		drawn.Animation.Parameters.TrySet( "ironsights", _aim );
		drawn.Animation.Parameters.TrySet( "b_sprint", sprints );
	}

	protected override void ModifyCamera( CameraComponent camera, ref CameraView view )
	{
		if ( Owner is { ThirdPerson: false } )
			view.FieldOfView *= MathX.Lerp( 1f, .8f, _aim );
	}
}
